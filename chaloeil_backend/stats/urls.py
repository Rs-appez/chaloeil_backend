from django.urls import path, include
from . import views_api as api
from . import views as v

from rest_framework.routers import DefaultRouter

router = DefaultRouter()
router.register(r"statistics", api.StatisticsViewSet, basename="statistics")
router.register(r"teams", api.TeamViewSet, basename="team")
router.register(r"players", api.PlayerViewSet, basename="player")
router.register(r"qotdStatistics", api.QotdStatisticViewSet, basename="qotd_statistics")
router.register(r"sessions", api.SessionStatisticViewSet, basename="session_statistics")


urlpatterns = [
    path("api/", include(router.urls)),
    path("", v.index, name="index"),
    path("qotd-stats/", v.qotd_stats, name="qotd_stats"),
    path("leaderboard/", v.leaderboard_global, name="leaderboard_global"),
    path("leaderboard/<int:qotd_id>/", v.leaderboard, name="leaderboard"),
    path("avent-calendar/<int:qotd_id>/", v.avent_calendar, name="avent_calendar"),
]
