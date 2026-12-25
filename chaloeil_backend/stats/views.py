from itertools import groupby
from operator import itemgetter

from django.contrib.auth.decorators import permission_required
from django.db.models import Count, F, Window
from django.db.models.functions import Coalesce, Rank, TruncDate
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from question.models import QuestionOfTheDaySession, QuestionsOfTheDay

from .models import PlayerQotd, QotdStatistic, SessionStatistic, Statistic
from .serializers import GlobalLeaderboardSerializer, LeaderboardSerializer


@permission_required("chaloeil_backend.view_statistic")
def index(request):
    stats = Statistic.objects.all()
    data = Statistic.get_pourcentage(stats)
    return render(request, "index1.html", {"data": data})


@permission_required("chaloeil_backend.view_statistic")
def qotd_stats(request):
    qotd = QuestionsOfTheDay.objects.last()
    if not qotd:
        return render(request, "index1.html", {"data": []})

    stats = Statistic.objects.filter(
        question__questionsofthedayquestion__questions_of_the_day=qotd
    )
    data = Statistic.get_pourcentage(stats)
    return render(request, "index1.html", {"data": data})


def leaderboard_global(request):
    stats = (
        QotdStatistic.objects
        # .exclude(player__name="appez")
        .annotate(rank=Window(expression=Rank(), order_by=F("score").desc()))
        .annotate(session_count=Count("player__sessionstatistic"))
        .order_by("-score")
    )
    data = GlobalLeaderboardSerializer(stats, many=True).data
    return render(request, "leaderboard.html", {"participants": data})


def leaderboard(request, qotd_id):
    session = get_object_or_404(QuestionOfTheDaySession, id=qotd_id)
    stats = (
        SessionStatistic.objects.filter(session=session)
        # .exclude(player__name="appez")
        .annotate(rank=Window(expression=Rank(), order_by=F("score").desc()))
        .order_by("-score")
    )
    data = LeaderboardSerializer(stats, many=True).data
    return render(
        request, "sessionboard.html", {"participants": data, "session": session}
    )


def avent_calendar(request, qotd_id):
    session = get_object_or_404(QuestionOfTheDaySession, id=qotd_id)
    if session.number_of_questions != 24:
        return redirect("leaderboard", qotd_id=session.id)

    today = timezone.localdate()

    rows = (
        PlayerQotd.objects.filter(question_of_the_day__session=session)
        .annotate(points=Coalesce("score", 0))
        .annotate(day=TruncDate("question_of_the_day__date"))
        .annotate(
            rank=Window(
                expression=Rank(),
                partition_by=F("question_of_the_day__date"),
                order_by=F("points").desc(),
            )
        )
        .order_by("day", "-points", "player__name")
        .values_list("day", "player__name", "points", "rank")
    )

    days = []
    for number, (date, day_rows) in enumerate(
        groupby(rows, key=itemgetter(0)), start=1
    ):
        if date >= today:
            days.append({"number": number, "locked": True})
            continue
        day = [(player, points, rank) for _, player, points, rank in day_rows]
        days.append(
            {
                "number": number,
                "locked": False,
                "top3": [entry for entry in day if entry[2] <= 3],
                "ranking": day,
            }
        )

    days += [
        {"number": number, "locked": True}
        for number in range(len(days) + 1, session.number_of_questions + 1)
    ]

    return render(request, "avent_calendar.html", {"session": session, "days": days})
