from fastapi import APIRouter, Depends, Query

from app.models.Analytics import TrendPeriod, WasteTrend, WasteScoreSummary, ProductUsage, ProductWasteRisk
from app.models.ProduceItem import ProduceItem
from app.models.ProductInsight import ProductInsight

from app.actions.authorization_actions import authorization_actions
from app.actions.analytics_actions import analytics_actions

from typing import Optional

router = APIRouter()

# returns wasted/consumed counts per week or month for the signed-in user
# query param validation: https://fastapi.tiangolo.com/tutorial/query-params-str-validations/
@router.get("/analytics/wasteTrend", tags=['Analytics'], response_model=WasteTrend)
def get_waste_trend(
    period: TrendPeriod = TrendPeriod.week,
    periods: int = Query(6, ge=1, le=24),
    family: bool = False,
    user = Depends(authorization_actions.verify_user_token)
):
    return analytics_actions.get_waste_trend(user["uid"], period, periods, family)

@router.get("/analytics/wasteScore", tags=['Analytics'], response_model=WasteScoreSummary)
def get_waste_score(user = Depends(authorization_actions.verify_user_token)):
    return analytics_actions.get_waste_score(user["uid"])

# returns consumed / usedInRecipe / wasted counts for the signed-in user; no days means all time
@router.get("/analytics/productUsage", tags=['Analytics'], response_model=ProductUsage)
def product_usage_overview(days: Optional[int] = Query(None, ge=1, le=3650), family: bool = False, user = Depends(authorization_actions.verify_user_token)):
    return analytics_actions.get_product_usage_overview(user["uid"], days, family)

#https://realpython.com/python-optional-arguments/
#https://fastapi.tiangolo.com/tutorial/query-params/
@router.get("/analytics/categoryWaste", tags=['Analytics'])
def categories_wasted(familyId: str = "", user = Depends(authorization_actions.verify_user_token)):
    return analytics_actions.get_categories_wasted(user["uid"], familyId)

@router.get("/analytics/familyLeaderboard", tags=['Analytics'])
def family_leaderboard(user = Depends(authorization_actions.verify_user_token)):
    return analytics_actions.get_family_leaderboard(user["uid"])

@router.get("/analytics/wasteRisk", tags=['Analytics'], response_model=list[ProductWasteRisk])
def get_waste_risks(family: bool = False, user = Depends(authorization_actions.verify_user_token)):
    return analytics_actions.get_waste_risks(user["uid"], family)

@router.get("/analytics/productInsights", tags=['Analytics'], response_model=ProductInsight)
def get_product_insights(productType: str, user = Depends(authorization_actions.verify_user_token)):
    return analytics_actions.get_product_insights(user["uid"], productType)

@router.post("/analytics/pickedProduce", tags=['Analytics'])
def picked_produce(produceItem: ProduceItem, user = Depends(authorization_actions.verify_user_token)):
    return analytics_actions.post_picked_produce(user["uid"], produceItem)

@router.get("/analytics/getClassificationOverview", tags=['Analytics'])
def classification_stats(user = Depends(authorization_actions.verify_user_token)):
    return analytics_actions.build_classification_stats()