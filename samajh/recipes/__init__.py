"""The six questions Samajh can answer. Order = order shown to the user."""
from . import compare, drivers, explore, forecast, groups, predict
from .base import NotReady, Result

RECIPES = [explore, groups, drivers, predict, compare, forecast]
BY_ID = {r.ID: r for r in RECIPES}

__all__ = ["RECIPES", "BY_ID", "NotReady", "Result"]
