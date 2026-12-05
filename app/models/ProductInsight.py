from pydantic import BaseModel
from typing import Optional
from enum import Enum

# Product Insights
class ProductInsightType(str, Enum):
    greatJob = "greatJob"
    arrivedDamaged = "arrivedDamaged"
    storedIncorrectly = "storedIncorrectly"
    overbought = "overbought"
    spoiledEarly = "spoiledEarly"
    easilyForgotten = "easilyForgotten"

class InsightScope(str, Enum):
    user = "user"
    family = "family"

# insight stays None when there is nothing to tell the user
class ProductInsight(BaseModel):
    insight: Optional[ProductInsightType] = None
    scope: InsightScope
