"""DRF API views for authentication and user profile endpoints."""

from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import services
from apps.accounts.serializers import (
    LoginInputSerializer,
    LoginOutputSerializer,
    LogoutInputSerializer,
    LogoutOutputSerializer,
    ProfileUpdateInputSerializer,
    RegisterInputSerializer,
    TokenRefreshInputSerializer,
    TokenRefreshOutputSerializer,
    UserOutputSerializer,
)
from apps.common.throttling import AuthRateThrottle


class PublicAuthAPIView(APIView):
    """Base view for unauthenticated auth endpoints preserving 401 WWW-Authenticate headers."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AuthRateThrottle]

    def get_authenticate_header(self, request) -> str:
        return "Bearer"


class RegisterAPIView(PublicAuthAPIView):
    """Register a new ATTENDEE or ORGANIZER account."""

    @extend_schema(
        tags=["Auth"],
        summary="Register a new user account",
        request=RegisterInputSerializer,
        responses={201: UserOutputSerializer},
    )
    def post(self, request):
        serializer = RegisterInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = services.register_user(**serializer.validated_data)
        return Response(UserOutputSerializer(user).data, status=status.HTTP_201_CREATED)


class LoginAPIView(PublicAuthAPIView):
    """Authenticate with email and password to receive JWT access & refresh tokens."""

    @extend_schema(
        tags=["Auth"],
        summary="Login with email and password",
        request=LoginInputSerializer,
        responses={200: LoginOutputSerializer},
    )
    def post(self, request):
        serializer = LoginInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user, tokens = services.authenticate_user(**serializer.validated_data)
        payload = {
            "access": tokens["access"],
            "refresh": tokens["refresh"],
            "user": UserOutputSerializer(user).data,
        }
        return Response(payload, status=status.HTTP_200_OK)


class TokenRefreshAPIView(PublicAuthAPIView):
    """Rotate refresh token and obtain a new JWT token pair."""

    @extend_schema(
        tags=["Auth"],
        summary="Refresh JWT access and refresh tokens",
        request=TokenRefreshInputSerializer,
        responses={200: TokenRefreshOutputSerializer},
    )
    def post(self, request):
        serializer = TokenRefreshInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        tokens = services.refresh_tokens(refresh_token=serializer.validated_data["refresh"])
        return Response(tokens, status=status.HTTP_200_OK)


class LogoutAPIView(APIView):
    """Blacklist the provided refresh token to end an API session."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Auth"],
        summary="Logout and blacklist refresh token",
        request=LogoutInputSerializer,
        responses={200: LogoutOutputSerializer},
    )
    def post(self, request):
        serializer = LogoutInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        services.logout_user(refresh_token=serializer.validated_data["refresh"])
        return Response({"detail": "Successfully logged out."}, status=status.HTTP_200_OK)


class MeAPIView(APIView):
    """Retrieve or update the authenticated user's profile."""

    permission_classes = [IsAuthenticated]

    @extend_schema(
        tags=["Auth"],
        summary="Get current authenticated user profile",
        responses={200: UserOutputSerializer},
    )
    def get(self, request):
        return Response(UserOutputSerializer(request.user).data, status=status.HTTP_200_OK)

    @extend_schema(
        tags=["Auth"],
        summary="Update current user profile",
        request=ProfileUpdateInputSerializer,
        responses={200: UserOutputSerializer},
    )
    def patch(self, request):
        serializer = ProfileUpdateInputSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        user = services.update_user_profile(user=request.user, **serializer.validated_data)
        return Response(UserOutputSerializer(user).data, status=status.HTTP_200_OK)
