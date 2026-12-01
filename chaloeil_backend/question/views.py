import random
from datetime import datetime, timedelta

from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.permissions import (
    DjangoModelPermissions,
    IsAdminUser,
    IsAuthenticated,
)
from rest_framework.request import Request
from rest_framework.response import Response
from .permissions import CanFlagQuestion
from stats.models import Player, PlayerQotd

from .models import (
    FlagReport,
    Question,
    QuestionOfTheDaySession,
    QuestionsOfTheDay,
    QuestionsOfTheDayQuestion,
    QuestionsOfTheDayStandalone,
)
from .serializers import (
    QuestionSerializer,
    QuestionsOfTheDaySerializer,
    SimpleQuestionSerializer,
)


class QuestionViewSet(viewsets.GenericViewSet[Question]):
    permission_classes = [IsAdminUser]
    queryset = Question.objects.all()

    @action(
        detail=False,
        methods=["get"],
        url_path="random_question",
        permission_classes=[IsAuthenticated],
    )
    def get_random_question(self, request: Request):
        category = request.query_params.get("category")
        nb = int(request.query_params.get("number", "1"))
        id_range = request.query_params.get("id_range")
        event = request.query_params.get("event", "false") == "true"

        questions = Question.objects.exclude(need_review=True)
        if id_range:
            try:
                id_range = id_range.split("-")
                questions = questions.filter(id__range=(id_range[0], id_range[1]))
            except Exception:
                return Response({"error": "id_range parameter is invalid"}, status=400)
        if category:
            questions = questions.filter(categories__category_text__iexact=category)
        if event:
            session = QuestionOfTheDaySession.objects.filter(
                active=True, date__lt=timezone.now()
            ).last()
            questions = Question.objects.exclude(
                id__in=QuestionsOfTheDayQuestion.objects.filter(
                    questions_of_the_day__session=session
                ).values("question_id")
            ).exclude(
                id__in=QuestionsOfTheDayStandalone.objects.filter(
                    session=session
                ).values("question_id")
            )

        question = questions.order_by("?")[:nb]

        if event:
            _ = QuestionsOfTheDayStandalone.objects.bulk_create(
                [
                    QuestionsOfTheDayStandalone(
                        question=q,
                        session=session,  # pyright: ignore[reportPossiblyUnboundVariable]
                    )
                    for q in question
                ]
            )

        serializer = QuestionSerializer(
            question, context={"request": request}, many=True
        )
        return Response(serializer.data)

    @action(
        detail=False,
        methods=["get"],
        url_path="questions_with",
        permission_classes=[IsAuthenticated],
    )
    def get_questions_with(self, request: Request):
        text = request.query_params.get("text")

        if not text:
            return Response({"error": "text parameter is required"}, status=400)

        questions = Question.objects.filter(question_text__icontains=text)

        serializer = QuestionSerializer(
            questions, context={"request": request}, many=True
        )
        return Response(serializer.data)

    @action(
        detail=False,
        methods=["get"],
        url_path="questions_without_answer",
        permission_classes=[IsAuthenticated],
    )
    def get_questions_without_answer(self, request: Request):
        questions = Question.objects.exclude(answers__is_correct=True)
        serializer = SimpleQuestionSerializer(
            questions, context={"request": request}, many=True
        )
        return Response(serializer.data)

    @action(
        detail=False,
        methods=["get"],
        url_path="questions_with_image",
        permission_classes=[IsAuthenticated],
    )
    def get_questions_with_image(self, request: Request):
        url = (
            request.query_params.get("url")
            if request.query_params.get("url") is not None
            else ""
        )
        questions = Question.objects.filter(
            image_url__isnull=False, image_url__icontains=url
        )
        page = self.paginate_queryset(questions)
        serializer = QuestionSerializer(page, context={"request": request}, many=True)

        return Response(serializer.data)

    @action(detail=True, methods=["post"], permission_classes=[CanFlagQuestion])
    def flag_for_review(self, request: Request, pk=None):
        player_id = request.data.get("player_id", None)
        if not player_id:
            return Response({"error": "User parameter is required"}, status=400)

        player = Player.objects.filter(discord_id=player_id).first()
        if not player:
            return Response({"error": "Player not found"}, status=404)

        _ = Question.objects.filter(id=pk).update(need_review=True)
        _ = FlagReport.objects.create(question_id=pk, player=player)

        return Response({"message": "Question flagged for review successfully"})


class QuestionsOfTheDayViewSet(viewsets.GenericViewSet[QuestionsOfTheDay]):
    permission_classes = [IsAdminUser]
    queryset = QuestionsOfTheDay.objects.all()
    serializer_class = QuestionsOfTheDaySerializer

    @action(
        detail=False,
        methods=["get"],
        url_path="qotd",
        permission_classes=[DjangoModelPermissions],
    )
    def get_qotd(self, request):
        """
        Get the Questions of the Day
        """
        player = request.query_params.get("player")
        if not player:
            return Response({"error": "Player not found"}, status=404)

        qotd = QuestionsOfTheDay.objects.last()
        if not qotd:
            return Response({"error": "No Questions of the Day found"}, status=404)

        is_player_answered = PlayerQotd.objects.filter(
            player__discord_id=player, question_of_the_day=qotd
        ).exists()

        if is_player_answered:
            return Response(
                {"error": "You have already answered today's Questions of the Day"},
                status=403,
            )

        today = datetime.now(qotd.date.tzinfo)
        if today > qotd.date + timedelta(hours=qotd.time_to_answer_hour):
            return Response(
                {"error": "Questions of the Day are not available yet"}, status=404
            )

        serializer = self.get_serializer(qotd)
        return Response(serializer.data)

    @action(
        detail=False,
        methods=["post"],
        url_path="generate_qotd",
        permission_classes=[DjangoModelPermissions],
    )
    def generate_qotd(self, request):
        """
        Generate Questions of the Day.
        """
        try:
            number_of_questions = random.randint(8, 12)
            number_of_questions = 4

            qotd = QuestionsOfTheDay.objects.create(
                number_of_questions=number_of_questions,
                time_to_answer_hour=16,
            )

            daily_message = qotd.session.daily_message

            return Response(
                {
                    "message": "Questions of the Day generated successfully",
                    "daily_message": daily_message,
                },
                status=201,
            )
        except ValueError as ve:
            return Response({"error": str(ve)}, status=400)
        except Exception as e:
            return Response({"error": str(e)}, status=500)


class QuestionsOfTheDayStandaloneViewSet(
    viewsets.GenericViewSet[QuestionsOfTheDayStandalone]
):
    permission_classes = [IsAdminUser]
    queryset = QuestionsOfTheDayStandalone.objects.all()

    @action(
        detail=False,
        methods=["post"],
        permission_classes=[DjangoModelPermissions],
    )
    def create_standalone_qotd(self, request):
        """
        Create a standalone Question of the Day.
        """
        try:
            session = QuestionOfTheDaySession.objects.filter(
                active=True, date__lt=datetime.now()
            ).last()
            if not session:
                return Response({"error": "No active session found"}, status=404)

            question_category = request.data.get("category", None)

            questions = (
                Question.objects.exclude(
                    id__in=QuestionsOfTheDayQuestion.objects.filter(
                        questions_of_the_day__session=session
                    ).values("question_id")
                )
                .exclude(
                    id__in=QuestionsOfTheDayStandalone.objects.filter(
                        session=session
                    ).values("question_id")
                )
                .exclude(need_review=True)
            )
            if question_category:
                questions = questions.filter(
                    categories__category_text__iexact=question_category
                )

            question = questions.order_by("?").first()

            _ = QuestionsOfTheDayStandalone.objects.create(
                question=question, session=session
            )

            question_serializer = QuestionSerializer(
                question, context={"request": request}
            ).data

            return Response(
                {
                    "message": "Standalone Question of the Day created successfully",
                    "question": question_serializer,
                },
                status=201,
            )
        except Exception as e:
            return Response({"error": str(e)}, status=500)
