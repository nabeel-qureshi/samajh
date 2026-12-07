"""The local web app. Listens on 127.0.0.1 only and requires a per-launch key."""
from __future__ import annotations

import html
import io
import json
import secrets
import zipfile
from pathlib import Path

import pandas as pd
from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from . import __version__
from .recipes import BY_ID, RECIPES, NotReady
from .workspace import Workspace, _csv_name

STATIC = Path(__file__).parent / "static"


def create_app(token: str, port: int) -> FastAPI:
    app = FastAPI(title="Samajh", docs_url=None, redoc_url=None, openapi_url=None)
    ws = Workspace()
    results: dict[str, dict] = {}
    allowed_hosts = {f"127.0.0.1:{port}", f"localhost:{port}"}

    @app.middleware("http")
    async def guard(request: Request, call_next):
        # Block DNS-rebinding and other websites: only our own address, only with the key.
        if request.headers.get("host") not in allowed_hosts:
            return Response("Not allowed", status_code=403)
        path = request.url.path
        if path.startswith("/api/") and not secrets.compare_digest(request.headers.get("x-samajh-key", ""), token):
            return Response("Missing key", status_code=403)
        if path == "/" and not secrets.compare_digest(request.query_params.get("key", ""), token):
            return HTMLResponse("<p style='font-family:sans-serif'>Please open Samajh from its icon or the link shown in its window.</p>",
                                status_code=403)
        resp = await call_next(request)
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Content-Security-Policy"] = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; "
                                                   "script-src 'self'; connect-src 'self'")
        return resp

    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.get("/")
    def index():
        page = (STATIC / "index.html").read_text(encoding="utf-8")
        return HTMLResponse(page.replace("{{KEY}}", token).replace("{{VERSION}}", __version__))

    # ------------------------------------------------------------- workspace
    @app.post("/api/files")
    async def add_files(files: list[UploadFile] = File(...)):
        for f in files:
            name = Path(f.filename or "file").name
            if Path(name).suffix.lower() not in (".csv", ".txt", ".tsv", ".xlsx", ".xlsm", ".xls", ".parquet"):
                ws.errors.append(f"{name}: skipped (only CSV, TXT and Excel files are supported).")
                continue
            ws.add_file(name, await f.read())
        ws.rebuild()
        return ws.state()

    @app.get("/api/workspace")
    def state():
        return ws.state()

    @app.post("/api/action")
    async def action(request: Request):
        ws.act(await request.json())
        return ws.state()

    @app.post("/api/open_path")
    async def open_path(request: Request):
        """Read files straight from a folder (or one file) on this computer, without uploading."""
        body = await request.json()
        raw = str(body.get("path", "")).strip().strip('"').strip("'")
        p = Path(raw).expanduser()
        if not raw or not p.exists():
            return JSONResponse({"error": f"Can't find “{raw}” on this computer. Check the path and try again."}, status_code=404)
        exts = (".csv", ".txt", ".tsv", ".xlsx", ".xlsm", ".xls", ".parquet")
        if p.is_file():
            files = [p]
        else:
            files = sorted(f for f in p.rglob("*") if f.is_file() and f.suffix.lower() in exts
                           and not f.name.startswith(("~$", ".")) and len(f.relative_to(p).parts) <= 3)
        if not files:
            return JSONResponse({"error": f"No CSV or Excel files found in “{raw}”."}, status_code=404)
        if len(files) > 200:
            return JSONResponse({"error": f"“{raw}” has {len(files)} files. Pick a smaller folder (up to 200 files)."}, status_code=400)
        for f in files:
            if f.suffix.lower() not in exts:
                ws.errors.append(f"{f.name}: skipped (only CSV, TXT and Excel files are supported).")
                continue
            ws.add_file(f.name, f.read_bytes())
        ws.rebuild()
        return ws.state()

    @app.post("/api/reset")
    def reset():
        ws.reset()
        results.clear()
        return ws.state()

    @app.get("/api/preview")
    def preview(table: str):
        _known(ws, table)
        return ws.preview(table)

    @app.get("/api/values")
    def values(table: str, column: str):
        _known(ws, table)
        df = ws.frame(table)
        if column not in df.columns:
            raise HTTPException(404, "Unknown column")
        vc = df[column].astype("string").value_counts().head(30)
        return {"values": [{"value": v, "rows": int(n)} for v, n in vc.items()]}

    # --------------------------------------------------------------- recipes
    @app.get("/api/recipes")
    def recipes(table: str):
        _known(ws, table)
        prof = ws.profile(table)
        out = []
        for r in RECIPES:
            ready, reason = r.check(prof)
            fields = r.fields(prof) if ready else []
            for f in fields:
                if f["kind"] in ("column", "columns"):
                    f["options"] = [c["name"] for c in prof["columns"] if c["role"] in f["roles"]]
            out.append({"id": r.ID, "tag": r.TAG, "question": r.QUESTION, "gets": r.GETS,
                        "ready": ready, "reason": reason, "fields": fields})
        return {"table": table, "profile": prof, "recipes": out}

    @app.post("/api/run")
    async def run(request: Request):
        body = await request.json()
        table, rid, params = body.get("table"), body.get("recipe"), body.get("params") or {}
        _known(ws, table)
        if rid not in BY_ID:
            raise HTTPException(404, "Unknown question")
        prof = ws.profile(table)
        try:
            res = BY_ID[rid].run(ws.frame(table), params, prof, ws.view_code(table))
        except NotReady as e:
            return JSONResponse({"error": str(e)}, status_code=422)
        except Exception as e:  # noqa: BLE001 - show a friendly message, keep the app alive
            return JSONResponse({"error": f"Something went wrong while working this out ({type(e).__name__}: {e}). "
                                          "Try different columns, or tell us so we can fix it."}, status_code=500)
        rid_ = secrets.token_hex(6)
        results[rid_] = {"result": res, "table": table, "recipe": rid, "params": params}
        d = _jsonable(res.to_dict())
        d["id"] = rid_
        d["table"] = table
        return d

    # --------------------------------------------------------------- exports
    @app.get("/api/result/{rid}/report.html")
    def report(rid: str):
        r = _get(results, rid)
        return Response(_report_html(r["result"], r["table"]).encode("utf-8"), media_type="text/html",
                        headers={"Content-Disposition": f'attachment; filename="samajh_{r["recipe"]}_report.html"'})

    @app.get("/api/result/{rid}/python.zip")
    def python_zip(rid: str):
        r = _get(results, rid)
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("samajh_steps.py", r["result"].code)
            for t in r["table"].split(" + "):
                z.writestr(_csv_name(t), ws.export_clean_csv(t))
            z.writestr("cleaning_steps.txt", "\n".join(f"- [{s.table}] {s.text}" for s in ws.steps if s.kind == "done"))
            z.writestr("settings.json", json.dumps(r["params"], indent=2, default=str))
        return Response(buf.getvalue(), media_type="application/zip",
                        headers={"Content-Disposition": f'attachment; filename="samajh_{r["recipe"]}_python.zip"'})

    @app.get("/api/result/{rid}/data.xlsx")
    def excel(rid: str):
        r = _get(results, rid)
        df = r["result"].data if r["result"].data is not None else ws.frame(r["table"])
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as xw:
            _excel_safe(df).to_excel(xw, sheet_name="Data", index=False)
            for i, t in enumerate(r["result"].tables[:5]):
                pd.DataFrame(t["rows"], columns=t["columns"]).to_excel(xw, sheet_name=f"Table {i + 1}", index=False)
        return Response(buf.getvalue(), media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                        headers={"Content-Disposition": f'attachment; filename="samajh_{r["recipe"]}_data.xlsx"'})

    @app.get("/api/clean.csv")
    def clean_csv(table: str):
        if table not in ws.tables:
            raise HTTPException(404, "Unknown table")
        return Response(ws.export_clean_csv(table), media_type="text/csv",
                        headers={"Content-Disposition": f'attachment; filename="{_csv_name(table)}"'})

    return app


# ------------------------------------------------------------------ helpers
def _known(ws: Workspace, table: str):
    if table not in ws.analysis_tables():
        raise HTTPException(404, "Unknown table. Add your files again.")


def _get(results, rid):
    if rid not in results:
        raise HTTPException(404, "This result has expired. Run the question again.")
    return results[rid]


def _jsonable(o):
    import numpy as np
    if isinstance(o, dict):
        return {str(k): _jsonable(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_jsonable(v) for v in o]
    if isinstance(o, (np.integer,)):
        return int(o)
    if isinstance(o, (np.floating,)):
        return None if np.isnan(o) else float(o)
    if isinstance(o, float) and o != o:
        return None
    if isinstance(o, (np.bool_,)):
        return bool(o)
    return o


def _excel_safe(df: pd.DataFrame) -> pd.DataFrame:
    out = df.copy()
    for c in out.columns:
        if isinstance(out[c].dtype, pd.DatetimeTZDtype):
            out[c] = out[c].dt.tz_localize(None)
    return out.head(1_000_000)


def _report_html(res, table: str) -> str:
    e = html.escape
    parts = [f"<h1>{e(res.headline)}</h1>", f"<p class='tag'>{e(res.tag)} · {e(table)}</p>",
             f"<h2>In plain words</h2><p>{e(res.summary)}</p>"]
    if res.todo:
        parts.append(f"<h2>What you could do</h2><p>{e(res.todo)}</p>")
    if res.limits:
        parts.append(f"<h2>What this can’t tell you</h2><p>{e(res.limits)}</p>")
    for w in res.warnings:
        parts.append(f"<p class='warn'>{e(w)}</p>")
    for c in res.charts:
        parts.append(f"<figure><figcaption>{e(c['title'])}</figcaption><img alt='{e(c['alt'])}' src='data:image/png;base64,{c['png']}'>"
                     f"<p class='note'>{e(c.get('note', ''))}</p></figure>")
    for t in res.tables:
        head = "".join(f"<th>{e(str(h))}</th>" for h in t["columns"])
        body = "".join("<tr>" + "".join(f"<td>{e(str(v))}</td>" for v in r) + "</tr>" for r in t["rows"])
        parts.append(f"<h2>{e(t['title'])}</h2><table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"
                     f"<p class='note'>{e(t.get('note', ''))}</p>")
    parts.append("<h2>How this was worked out</h2><ol>" + "".join(f"<li><b>{e(s['title'])}.</b> {e(s['text'])}</li>" for s in res.learn) + "</ol>")
    parts.append("<p class='note'>Made with Samajh, a free tool that runs on your own computer. Nothing was uploaded.</p>")
    return ("<!doctype html><html lang='en'><head><meta charset='utf-8'><title>" + e(res.headline) + "</title><style>"
            "body{font-family:Segoe UI,Arial,sans-serif;max-width:900px;margin:40px auto;padding:0 20px;color:#15202B;line-height:1.55}"
            "h1{font-size:28px;line-height:1.2}h2{font-size:19px;margin-top:28px}.tag{color:#0B5A54;font-weight:600;letter-spacing:.05em}"
            "img{max-width:100%}figure{margin:24px 0}figcaption{font-weight:600}.note{color:#5B6470;font-size:14px}"
            ".warn{background:#FDF6EC;padding:10px 14px;border-radius:8px}table{border-collapse:collapse;width:100%;font-size:14px}"
            "th,td{border-bottom:1px solid #E2E6EA;padding:8px;text-align:left}th{background:#F5F7F8}"
            "@media print{body{margin:0}}</style></head><body>" + "".join(parts) + "</body></html>")
