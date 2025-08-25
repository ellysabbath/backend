from django.db import IntegrityError
from rest_framework import status, generics
from rest_framework.decorators import api_view, permission_classes
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import IsAuthenticated, AllowAny
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework_simplejwt.tokens import RefreshToken
from django.contrib.auth import get_user_model
from django.contrib.auth import authenticate
from django.conf import settings
from django.template.loader import render_to_string
from django.core.mail import EmailMessage
from allauth.account.models import EmailConfirmationHMAC, EmailAddress
from django.utils import timezone
from .serializers import (
    UserRegistrationSerializer, UserProfileSerializer, 
    UserUpdateSerializer
)
from .models import UserProfile
from .models import *
from .serializers import (
   
    MessageSerializer,
    PasswordResetRequestSerializer,
    PasswordResetConfirmSerializer
)

User = get_user_model()

# views.py
from rest_framework_simplejwt.views import TokenObtainPairView
from rest_framework.response import Response
from rest_framework import status
from django.utils import timezone
from .models import CustomUser
from .serializers import UserProfileSerializer,UserUpdateSerializer

class CustomTokenObtainPairView(TokenObtainPairView):
    def post(self, request, *args, **kwargs):
        email = request.data.get('email')
        password = request.data.get('password')
        
        try:
            user = CustomUser.objects.get(email=email)
        except CustomUser.DoesNotExist:
            return Response({'error': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)
            
        if not user.check_password(password):
            return Response({'error': 'Invalid credentials'}, status=status.HTTP_401_UNAUTHORIZED)
            
        # Check if email is verified
        if hasattr(user, 'email_verified') and not user.email_verified:
            return Response({
                'error': 'Please verify your email before logging in',
                'needs_verification': True
            }, status=status.HTTP_401_UNAUTHORIZED)
        
        # Call parent to generate tokens
        response = super().post(request, *args, **kwargs)

        if response.status_code == 200:
            # Add user data to the response
            user_data = UserProfileSerializer(user).data
            response.data['user'] = user_data

            # Update last login
            user.last_login = timezone.now()
            user.save(update_fields=['last_login'])

        return response
class RegisterView(APIView):
    permission_classes = [AllowAny]
    
    def post(self, request):
        """Handle registration"""
        serializer = UserRegistrationSerializer(data=request.data)
        
        if serializer.is_valid():
            try:
                user = serializer.save()
                
                # Send verification email
                self.send_verification_email(user)
                
                return Response({
                    'message': 'Registration successful. Please check your email to verify your account.',
                    'user_id': user.id,
                    'email': user.email
                }, status=status.HTTP_201_CREATED)
                
            except IntegrityError:
                return Response({
                    'error': 'A user with this email already exists.',
                    'email': ['User with this email address already exists.']
                }, status=status.HTTP_400_BAD_REQUEST)
            except Exception as e:
                return Response({
                    'error': 'Registration failed. Please try again.'
                }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    def send_verification_email(self, user):
        """Send email verification using django-allauth"""
        try:
            email_address = EmailAddress.objects.create(
                user=user,
                email=user.email,
                primary=True,
                verified=False
            )
            
            # Create confirmation and get key
            confirmation = EmailConfirmationHMAC(email_address)
            
            # Build activation URL
            activation_url = '{}/verify-email/{}'.format(
                getattr(settings, 'FRONTEND_URL', 'http://localhost:3000'),
                confirmation.key
            )
        
            # if settings.DEBUG:
            #     print(f"=== EMAIL VERIFICATION URL ===")
            #     print(f"User: {user.email}")
            #     print(f"Verification URL: {activation_url}")
            #     print(f"================================")
            #     return
                
            # Send email
            
            subject = "Verify your account"
            message = render_to_string('email_verification.html', {
                'user': user,
                'activation_url': activation_url,
                'expiry_days': getattr(settings, 'EMAIL_CONFIRMATION_EXPIRE_DAYS', 1),
            })
            
            email = EmailMessage(subject, message, to=[user.email])
            email.content_subtype = "html"
            email.send()
            
        except Exception as e:
            # Log the error but don't fail registration
            print(f"Failed to send verification email: {e}")
            import traceback
            traceback.print_exc()

class VerifyEmailView(APIView):
    permission_classes = (AllowAny,)

    def get(self, request, key):
        try:
            confirmation = EmailConfirmationHMAC.from_key(key)
            if not confirmation :
                return Response({'error': 'Invalid or expired confirmation key'}, status=status.HTTP_400_BAD_REQUEST)

            
            email_address = confirmation.email_address      
           
            
            if email_address.verified:
                return Response({'message': 'Email already verified'}, status=status.HTTP_200_OK)
            
            confirmed  = confirmation.confirm(request)
            if not confirmed:
                return Response({'error': 'Invalid or expired confirmation key'}, status=status.HTTP_400_BAD_REQUEST)
            
            email_address.refresh_from_db()
            
            # Update user profile - Make sure this field exists in your User model
            user = email_address.user
            if hasattr(user, 'email_verified'):
                user.email_verified = True
                user.save()
            
            refresh = RefreshToken.for_user(user)
            
            return Response({
                'message': 'Email verified successfully',
                'refresh': str(refresh),
                'access': str(refresh.access_token),
                'user': UserProfileSerializer(user).data
            }, status=status.HTTP_200_OK)
        except Exception as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)
        
class ResendVerificationView(APIView):
    """Resend email verification"""
    permission_classes = [AllowAny]
    
    def post(self, request):
        email = request.data.get('email')
        
        if not email:
            return Response({
                'error': 'Email is required'
            }, status=status.HTTP_400_BAD_REQUEST)
        
        try:
            user = User.objects.get(email=email)
            
            # Check if already verified
            if hasattr(user, 'email_verified') and user.email_verified:
                return Response({
                    'message': 'Email is already verified'
                }, status=status.HTTP_200_OK)
            
            # Resend verification email
            self.send_verification_email(user)
            
            return Response({
                'message': 'Verification email sent successfully'
            }, status=status.HTTP_200_OK)
            
        except User.DoesNotExist:
            return Response({
                'error': 'User with this email does not exist'
            }, status=status.HTTP_404_NOT_FOUND)
    
    def send_verification_email(self, user):
        """Send email verification using django-allauth"""
        try:
            email_address = EmailAddress.objects.create(
                user=user,
                email=user.email,
                primary=True,
                verified=False
            )
            
            confirmation = EmailConfirmationHMAC(email_address)
            
            activation_url = '{}/verify-email/{}'.format(
                getattr(settings, 'FRONTEND_URL', 'http://localhost:3000'),
                confirmation.key
            )
            
            subject = "Verify your account"
            message = render_to_string('email_verification.html', {
                'user': user,
                'activation_url': activation_url,
                'expiry_days': getattr(settings, 'EMAIL_CONFIRMATION_EXPIRE_DAYS', 1),
            })
            
            email = EmailMessage(subject, message, to=[user.email])
            email.content_subtype = "html"
            email.send()
            
        except Exception as e:
            print(f"Failed to send verification email: {e}")


class UserProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated]

    def get_object(self):
        # Users can only access their own profile unless they're admin
        user_id = self.kwargs.get('user_id')
        if user_id and self.request.user.is_admin():
            return get_object_or_404(CustomUser, id=user_id)
        return self.request.user
    
    def get_serializer_class(self):
        if self.request.method in ['PUT', 'PATCH']:
            return UserUpdateSerializer
        return UserProfileSerializer


class UpdateProfileView(generics.UpdateAPIView):
    serializer_class = UserUpdateSerializer
    permission_classes = [IsAuthenticated]
    
    def get_object(self):
        return self.request.user
    
    def patch(self, request, *args, **kwargs):
        response = super().patch(request, *args, **kwargs)
        if response.status_code == 200:
            response.data = UserProfileSerializer(self.get_object()).data
        return response
    
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout_view(request):
    try:
        refresh_token = request.data.get('refresh_token')
        token = RefreshToken(refresh_token)
        token.blacklist()
        return Response({'message': 'Successfully logged out.'})
    except Exception as e:
        return Response({'error': 'Invalid token.'}, status=status.HTTP_400_BAD_REQUEST)





# views.py
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.decorators import api_view, permission_classes
from django.shortcuts import get_object_or_404
from .models import CustomUser
from .serializers import UserProfileSerializer
from .permissions import IsOwnerOrAdmin, IsAdmin

class UserProfileView(generics.RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrAdmin]

    def get_object(self):
        # Users can only access their own profile unless they're admin
        user_id = self.kwargs.get('user_id')
        if user_id and self.request.user.is_admin():
            return get_object_or_404(CustomUser, id=user_id)
        return self.request.user

class UserListView(generics.ListAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdmin]
    queryset = CustomUser.objects.all()

@api_view(['GET'])
@permission_classes([permissions.IsAuthenticated])
def current_user_data(request):
    """
    API endpoint that returns the current user's data.
    Users can only see their own data unless they're admin.
    """
    user_id = request.query_params.get('user_id')
    
    if user_id and request.user.is_admin():
        # Admin can view any user's data
        user = get_object_or_404(CustomUser, id=user_id)
    else:
        # Regular users can only view their own data
        user = request.user
    
    serializer = UserProfileSerializer(user)
    return Response(serializer.data)

# Example of a model that belongs to a user
class UserContentListView(generics.ListAPIView):
    """
    Example view that shows how to filter content by user
    """
    permission_classes = [permissions.IsAuthenticated, IsOwnerOrAdmin]
    serializer_class = UserRegistrationSerializer  # Replace with your actual serializer
    
    def get_queryset(self):
        user_id = self.kwargs.get('user_id')
        
        if user_id and self.request.user.is_admin():
            # Admin can view any user's content
            queryset = UserRegistrationSerializer.objects.filter(user__id=user_id)
        else:
            # Regular users can only view their own content
            queryset = CustomUser.objects.filter(user=self.request.user)
        
        return queryset
    


# Additional views needed for the URLs
from rest_framework import generics, status
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from .permissions import IsAdmin

class AdminUserDetailView(generics.RetrieveUpdateAPIView):
    serializer_class = UserProfileSerializer
    permission_classes = [IsAuthenticated, IsAdmin]
    queryset = CustomUser.objects.all()
    lookup_field = 'id'

from django.contrib.auth.tokens import default_token_generator
from django.utils.http import urlsafe_base64_encode, urlsafe_base64_decode
from django.utils.encoding import force_bytes, force_str
from django.urls import reverse
from django.core.mail import send_mail
from django.conf import settings
from .serializers import PasswordResetConfirmSerializer,ChangePasswordSerializer,PasswordResetRequestSerializer

class ChangePasswordView(generics.UpdateAPIView):
    permission_classes = [IsAuthenticated]
    serializer_class = ChangePasswordSerializer
    
    def update(self, request, *args, **kwargs):
        user = request.user
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        data = serializer.validated_data
        
        if not user.check_password(data['current_password']):
            return Response(
                {'error': 'Current password is incorrect'}, 
                status=status.HTTP_400_BAD_REQUEST
            )
        
        user.set_password(data['new_password'])
        user.save()
        return Response({'message': 'Password changed successfully'})

class PasswordResetRequestView(generics.GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = PasswordResetRequestSerializer
    
    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        
        email = serializer.validated_data['email']
        
        try:
            user = User.objects.get(email=email)
            
            # Generate password reset token
            token = default_token_generator.make_token(user)
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            
            # Build reset URL
            reset_url = f"{settings.FRONTEND_URL}/password-reset-confirm/{uid}/{token}/"
            
            # Send email
            subject = "Password Reset Request"
            message = f"""
            Hello {user.first_name},
            
            You requested a password reset for your account.
            
            Please click the link below to reset your password:
            {reset_url}
            
            If you didn't request this, please ignore this email.
            
            Thanks,
            The Team
            """
            
            send_mail(
                subject,
                message,
                settings.DEFAULT_FROM_EMAIL,
                [user.email],
                fail_silently=False,
            )
            
            return Response({
                'message': 'Password reset email sent successfully',
                'uid': uid,
                'token': token
            })
            
        except User.DoesNotExist:
            # For security reasons, don't reveal if email exists or not
            return Response({
                'message': 'If that email exists in our system, we have sent a password reset link.'
            })
class PasswordResetConfirmView(generics.GenericAPIView):
    permission_classes = [AllowAny]
    serializer_class = PasswordResetConfirmSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        data = serializer.validated_data
        uid = data['uid']
        token = data['token']
        new_password = data['new_password']

        try:
            # Decode user ID
            user_id = force_str(urlsafe_base64_decode(uid))
            user = User.objects.get(pk=user_id)

            # Check if token is valid
            if not default_token_generator.check_token(user, token):
                return Response(
                    {'error': 'Invalid or expired reset token'},
                    status=status.HTTP_400_BAD_REQUEST
                )

            # Set new password
            user.set_password(new_password)
            user.save()

            return Response({'message': 'Password reset successfully'})

        except (TypeError, ValueError, OverflowError, User.DoesNotExist):
            return Response(
                {'error': 'Invalid reset link'},
                status=status.HTTP_400_BAD_REQUEST
            )



# =====================ALL USER LISTS========
from rest_framework import generics, permissions
from .models import CustomUser  # Your User model
from .serializers import UserProfileSerializer

class AllUsersListView(generics.ListAPIView):
    """
    API view to fetch all users.
    """
    permission_classes = [permissions.AllowAny]  # Only authenticated users can access
    queryset = User.objects.all()
    serializer_class = UserProfileSerializer


# =============================CRUD OPERATIONS FOR USER=====================
from rest_framework import viewsets, permissions, status
from rest_framework.response import Response
from .models import CustomUser
from .serializers import UserProfileSerializer

class UserViewSet(viewsets.ModelViewSet):
    """
    API for listing, creating, updating, and deleting users.
    """
    queryset = User.objects.all()
    serializer_class = UserProfileSerializer
    permission_classes = [permissions.AllowAny]  # Admin only if needed

    def create(self, request, *args, **kwargs):
        """
        Override create to handle password hashing.
        """
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        headers = self.get_success_headers(serializer.data)
        return Response(serializer.data, status=status.HTTP_201_CREATED, headers=headers)

    def update(self, request, *args, **kwargs):
        """
        Update user details, optionally handle password.
        """
        partial = kwargs.pop('partial', False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)
        return Response(serializer.data)

    def destroy(self, request, *args, **kwargs):
        """
        Delete a user
        """
        instance = self.get_object()
        self.perform_destroy(instance)
        return Response(status=status.HTTP_204_NO_CONTENT)

from rest_framework import viewsets, permissions, status
from rest_framework.response import Response
from rest_framework.generics import ListAPIView
from rest_framework.exceptions import NotFound, ValidationError
from django.db.models import Q
from .models import Department, DepartmentContent
from .serializers import DepartmentSerializer, DepartmentContentSerializer

class DepartmentsViewSet(viewsets.ModelViewSet):
    queryset = Department.objects.all()
    serializer_class = DepartmentSerializer
    permission_classes = [permissions.AllowAny]

class DepartmentContentsViewSet(viewsets.ModelViewSet):
    serializer_class = DepartmentContentSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        queryset = DepartmentContent.objects.all()
        department_name = self.request.query_params.get('department_name', None)
        department_id = self.request.query_params.get('department', None)

        if department_name:
            queryset = queryset.filter(
                Q(department__department_name__icontains=department_name)
            )

        if department_id:
            queryset = queryset.filter(department=department_id)

        return queryset.select_related('department')

    def update(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            serializer = self.get_serializer(instance, data=request.data, partial=True)
            serializer.is_valid(raise_exception=True)
            self.perform_update(serializer)
            return Response(serializer.data)
        except ValidationError as e:
            return Response({'error': str(e)}, status=status.HTTP_400_BAD_REQUEST)

class DepartmentContentsByDepartment(ListAPIView):
    serializer_class = DepartmentContentSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        department_id = self.kwargs['department_id']
        return DepartmentContent.objects.filter(department_id=department_id)

class DepartmentContentsByName(ListAPIView):
    serializer_class = DepartmentContentSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        department_name = self.kwargs['department_name']
        try:
            department = Department.objects.get(department_name__iexact=department_name)
            return DepartmentContent.objects.filter(department=department)
        except Department.DoesNotExist:
            raise NotFound(detail="Department not found")





from rest_framework import generics, permissions
from .models import Message, Contact
from .serializers import MessageSerializer, ContactSerializer

# Contact Views
class ContactListCreateAPIView(generics.ListCreateAPIView):
    queryset = Contact.objects.filter(is_active=True)
    serializer_class = ContactSerializer
    permission_classes = [permissions.AllowAny]

class ContactRetrieveUpdateDestroyAPIView(generics.RetrieveUpdateDestroyAPIView):
    queryset = Contact.objects.all()
    serializer_class = ContactSerializer
    permission_classes = [permissions.AllowAny]

    def perform_destroy(self, instance):
        # Soft delete instead of actual deletion
        instance.is_active = False
        instance.save()



from rest_framework import viewsets, permissions
from rest_framework.generics import ListAPIView
from rest_framework.exceptions import NotFound
from django.db.models import Q
from .models import DepartmentMembers,DepartmentAssets
from .serializers import DepartmentMembersSerializer,DepartmentAssetsSerializer

class DepartmentMembersViewSet(viewsets.ModelViewSet):
    serializer_class = DepartmentMembersSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        queryset = DepartmentMembers.objects.all()
        department_id = self.request.query_params.get('department', None)
        membership_number = self.request.query_params.get('membership_number', None)

        if department_id:
            queryset = queryset.filter(department=department_id)

        if membership_number:
            queryset = queryset.filter(membership_number__icontains=membership_number)

        return queryset.select_related('department')

class DepartmentMembersByDepartment(ListAPIView):
    serializer_class = DepartmentMembersSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        department_id = self.kwargs['department_id']
        return DepartmentMembers.objects.filter(department_id=department_id)

class DepartmentMembersByMembershipNumber(ListAPIView):
    serializer_class = DepartmentMembersSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        membership_number = self.kwargs['membership_number']
        return DepartmentMembers.objects.filter(membership_number__iexact=membership_number)







from .models import DepartmentReport
from .serializers import DepartmentReportSerializer

import logging
from django.utils import timezone
from rest_framework import viewsets, permissions, serializers
from rest_framework.response import Response
from .models import DepartmentReport
from .serializers import DepartmentReportSerializer

# Set up logger
logger = logging.getLogger(__name__)

class DepartmentReportsViewSet(viewsets.ModelViewSet):
    serializer_class = DepartmentReportSerializer
    permission_classes = [permissions.AllowAny]  # Consider changing to IsAuthenticated

    def get_queryset(self):
        queryset = DepartmentReport.objects.all()
        department_id = self.request.query_params.get('department')
        report_type = self.request.query_params.get('report_type')

        if department_id:
            queryset = queryset.filter(department=department_id)
        if report_type:
            queryset = queryset.filter(report_type=report_type)

        return queryset.select_related('department')

    def update(self, request, *args, **kwargs):
        instance = self.get_object()
        partial = kwargs.pop('partial', False)

        # Handle file upload separately if needed
        file_upload = request.data.get('file_upload')
        if file_upload and isinstance(file_upload, str):
            # If file_upload is a string (existing file path), exclude from data
            data = request.data.copy()
            data.pop('file_upload', None)
        else:
            data = request.data

        serializer = self.get_serializer(
            instance,
            data=data,
            partial=partial
        )
        serializer.is_valid(raise_exception=True)

        self.perform_update(serializer)

        # Handle file upload after initial save if needed
        if file_upload and not isinstance(file_upload, str):
            instance.file_upload = file_upload
            instance.save()

        return Response(serializer.data)

    def perform_update(self, serializer):
        try:
            # Add any pre-save logic here
            instance = serializer.save()

            # Update last_modified timestamp
            instance.last_modified = timezone.now()
            instance.save()

            # Log the update
            user = self.request.user if self.request.user.is_authenticated else "Anonymous"
            logger.info(
                f"Report {instance.id} updated by {user}. "
                f"Changes: {serializer.validated_data}"
            )

        except Exception as e:
            logger.error(
                f"Error updating report {instance.id if 'instance' in locals() else 'unknown'}: {str(e)}",
                exc_info=True
            )
            raise serializers.ValidationError({
                'status': 'error',
                'message': 'Failed to save changes',
                'detail': str(e)
            })

    def partial_update(self, request, *args, **kwargs):
        """Explicitly support PATCH for partial updates"""
        kwargs['partial'] = True
        return self.update(request, *args, **kwargs)
class DepartmentReportsByDepartment(ListAPIView):
    serializer_class = DepartmentReportSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        department_id = self.kwargs['department_id']
        return DepartmentReport.objects.filter(department_id=department_id)

class DepartmentReportsByType(ListAPIView):
    serializer_class = DepartmentReportSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        report_type = self.kwargs['report_type']
        return DepartmentReport.objects.filter(report_type=report_type)





class DepartmentAssetsViewSet(viewsets.ModelViewSet):
    serializer_class = DepartmentAssetsSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        queryset = DepartmentAssets.objects.all()
        department_id = self.request.query_params.get('department', None)
        AssetName = self.request.query_params.get('AssetName', None)

        if department_id:
            queryset = queryset.filter(department=department_id)

        if AssetName:
            queryset = queryset.filter(AssetName__icontains=AssetName)


        return queryset.select_related('department')

class DepartmentAssetsByDepartment(ListAPIView):
    serializer_class = DepartmentAssetsSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        department_id = self.kwargs['department_id']
        return DepartmentAssets.objects.filter(department_id=department_id)

class DepartmentAssetsByName(ListAPIView):
    serializer_class = DepartmentMembersSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        asset_name = self.kwargs['assetName']
        return DepartmentAssets.objects.filter(asset_name__iexact=asset_name)





    from rest_framework import viewsets, permissions
from rest_framework.generics import ListAPIView
from .models import DepartmentOrder
from .serializers import DepartmentOrderSerializer

class DepartmentOrderViewSet(viewsets.ModelViewSet):
    serializer_class = DepartmentOrderSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        queryset = DepartmentOrder.objects.all()
        department_id = self.request.query_params.get('department', None)
        title = self.request.query_params.get('title', None)
        status = self.request.query_params.get('status', None)

        if department_id:
            queryset = queryset.filter(department=department_id)

        if title:
            queryset = queryset.filter(title__icontains=title)

        if status:
            queryset = queryset.filter(status__iexact=status)

        return queryset.select_related('department').order_by('-dateCreated')

class DepartmentOrderByDepartment(ListAPIView):
    serializer_class = DepartmentOrderSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        department_id = self.kwargs['department_id']
        return DepartmentOrder.objects.filter(department_id=department_id).order_by('-dateCreated')

class DepartmentOrderByStatus(ListAPIView):
    serializer_class = DepartmentOrderSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        status = self.kwargs['status']
        return DepartmentOrder.objects.filter(status__iexact=status).order_by('-dateCreated')

class DepartmentOrderByTitle(ListAPIView):
    serializer_class = DepartmentOrderSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        title = self.kwargs['title']
        return DepartmentOrder.objects.filter(title__icontains=title).order_by('-dateCreated')




from rest_framework.permissions import IsAuthenticatedOrReadOnly
from .models import Comment
from .serializers import CommentSerializer
from rest_framework import viewsets
class CommentViewSet(viewsets.ModelViewSet):
    queryset = Comment.objects.all()
    serializer_class = CommentSerializer
    permission_classes = [AllowAny]
class MessageListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = MessageSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        queryset = Message.objects.all()
        # Filter messages by recipient if query param exists
        recipient = self.request.query_params.get('recipient')
        if recipient:
            queryset = queryset.filter(recipient=recipient)
        return queryset

    def perform_create(self, serializer):
        # Let the serializer handle creation and SMS sending
        serializer.save()

class MessageRetrieveUpdateDestroyAPIView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = MessageSerializer
    permission_classes = [permissions.AllowAny]

    def get_queryset(self):
        return Message.objects.all()

from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.parsers import MultiPartParser, FormParser
from rest_framework.exceptions import NotFound
from django.http import Http404
from django.conf import settings
from .models import HeaderImage
from .serializers import HeaderImageSerializer
from rest_framework.permissions import AllowAny

class HeaderImageListCreateAPIView(generics.ListCreateAPIView):
    queryset = HeaderImage.objects.all().order_by('-created_at')
    serializer_class = HeaderImageSerializer
    parser_classes = [MultiPartParser, FormParser]
    permission_classes = [AllowAny]  # Allow anyone to access

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    def perform_create(self, serializer):
        serializer.save()

    def list(self, request, *args, **kwargs):
        # Get the normal response
        response = super().list(request, *args, **kwargs)

        # If DEBUG=False, modify the image URLs to be absolute
        if not settings.DEBUG:
            for item in response.data:
                if 'image_url' in item and item['image_url']:
                    # Convert relative URL to absolute URL
                    if not item['image_url'].startswith(('http://', 'https://')):
                        item['image_url'] = request.build_absolute_uri(item['image_url'])

        return response


class HeaderImageRetrieveUpdateDestroyAPIView(generics.RetrieveUpdateDestroyAPIView):
    queryset = HeaderImage.objects.all()
    serializer_class = HeaderImageSerializer
    parser_classes = [MultiPartParser, FormParser]
    lookup_field = 'pk'
    permission_classes = [AllowAny]  # Allow anyone to access

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context['request'] = self.request
        return context

    def retrieve(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            serializer = self.get_serializer(instance)
            data = serializer.data

            # If DEBUG=False, modify the image URL to be absolute
            if not settings.DEBUG and 'image_url' in data and data['image_url']:
                if not data['image_url'].startswith(('http://', 'https://')):
                    data['image_url'] = request.build_absolute_uri(data['image_url'])

            return Response(data)
        except Http404:
            raise NotFound("Header image not found")

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop('partial', False)
        instance = self.get_object()

        # Handle image removal if image field is empty
        if 'image' in request.data and not request.data['image']:
            request.data.pop('image')

        serializer = self.get_serializer(
            instance,
            data=request.data,
            partial=partial
        )
        serializer.is_valid(raise_exception=True)
        self.perform_update(serializer)

        # Get the updated data
        response_data = serializer.data

        # If DEBUG=False, modify the image URL to be absolute
        if not settings.DEBUG and 'image_url' in response_data and response_data['image_url']:
            if not response_data['image_url'].startswith(('http://', 'https://')):
                response_data['image_url'] = request.build_absolute_uri(response_data['image_url'])

        if getattr(instance, '_prefetched_objects_cache', None):
            instance._prefetched_objects_cache = {}

        return Response(response_data)

    def destroy(self, request, *args, **kwargs):
        try:
            instance = self.get_object()
            self.perform_destroy(instance)
            return Response(
                {'message': 'Header image deleted successfully'},
                status=status.HTTP_204_NO_CONTENT
            )
        except Http404:
            return Response(
                {'error': 'Header image not found'},
                status=status.HTTP_404_NOT_FOUND
            )




from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.permissions import AllowAny
from django.shortcuts import get_object_or_404

from .models import Announcements, Timetable
from .serializers import AnnouncementsSerializer, TimetableSerializer

class AnnouncementsDetailAPIView(APIView):
    permission_classes = [AllowAny]

    def get_object(self, pk):
        return get_object_or_404(Announcements, pk=pk)

    def get(self, request, pk):
        announcement = self.get_object(pk)
        serializer = AnnouncementsSerializer(announcement)
        return Response(serializer.data)

    def put(self, request, pk):
        announcement = self.get_object(pk)
        serializer = AnnouncementsSerializer(announcement, data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        announcement = self.get_object(pk)
        announcement.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

class AnnouncementsListCreateAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        announcements = Announcements.objects.all()
        serializer = AnnouncementsSerializer(announcements, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = AnnouncementsSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)




from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status
from django.shortcuts import get_object_or_404
from django.http import FileResponse
from .models import Timetable
from .serializers import TimetableSerializer

class TimetableListCreateAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        timetables = Timetable.objects.all()
        serializer = TimetableSerializer(timetables, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = TimetableSerializer(data=request.data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class TimetableDetailAPIView(APIView):
    permission_classes = [AllowAny]

    def get_object(self, pk):
        return get_object_or_404(Timetable, pk=pk)

    def get(self, request, pk):
        timetable = self.get_object(pk)
        serializer = TimetableSerializer(timetable)
        return Response(serializer.data)

    def put(self, request, pk):
        timetable = self.get_object(pk)
        serializer = TimetableSerializer(timetable, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, pk):
        timetable = self.get_object(pk)
        if timetable.document:
            timetable.document.delete(save=False)
        timetable.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class TimetableDownloadAPIView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        timetable = get_object_or_404(Timetable, pk=pk)
        if not timetable.document:
            return Response({"error": "No document uploaded"}, status=status.HTTP_404_NOT_FOUND)
        response = FileResponse(timetable.document.open('rb'), as_attachment=True, filename=timetable.document.name.split("/")[-1])
        return response




    
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from .models import Message

class AfricasTalkingSMSCallbackAPIView(APIView):
    permission_classes = [permissions.AllowAny]  # No auth needed, Africa’s Talking will POST here

    def post(self, request, *args, **kwargs):
        data = request.data

        # Extract needed fields from Africa's Talking incoming message
        sender = data.get('from')  # sender phone number
        recipient = data.get('to')  # your Africastalking number
        text = data.get('text')  # message body

        # Optionally, you can validate these fields here

        # Save the message in your DB
        Message.objects.create(
            sender=None,  # or associate with a User if you want
            content=text,
            status='sent',  # Mark as sent because it's incoming message
            # you can add custom fields if your model supports them
        )

        # Respond with HTTP 200 OK so Africastalking knows you received it
        return Response({"status": "received"}, status=status.HTTP_200_OK)

    # =====================================BOOKS=======================
    import os
from django.http import FileResponse, Http404
from rest_framework import viewsets
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework import status
from .models import Book
from .serializers import BookSerializer


class BookViewSet(viewsets.ModelViewSet):
    queryset = Book.objects.all().order_by("-date_uploaded")
    serializer_class = BookSerializer

    # Custom action for downloading
    @action(detail=True, methods=["get"])
    def download(self, request, pk=None):
        book = self.get_object()
        file_path = book.book_file.path
        if os.path.exists(file_path):
            return FileResponse(open(file_path, "rb"), as_attachment=True, filename=os.path.basename(file_path))
        raise Http404("File not found")


# ==========================================ABOUT US=====================================
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from .models import TeamMember, Statistic, CompanyInfo, Testimonial
from .serializers import (
    TeamMemberSerializer, 
    StatisticSerializer, 
    CompanyInfoSerializer, 
    TestimonialSerializer
)

class TeamMemberViewSet(viewsets.ModelViewSet):
    queryset = TeamMember.objects.filter(is_active=True)
    serializer_class = TeamMemberSerializer

    def get_queryset(self):
        return TeamMember.objects.filter(is_active=True).order_by('order', 'created_at')

    def perform_destroy(self, instance):
        # Soft delete instead of actual deletion
        instance.is_active = False
        instance.save()

    @action(detail=False, methods=['get'])
    def all_members(self, request):
        # Get all members including inactive (for admin purposes)
        if request.user.is_staff:
            members = TeamMember.objects.all().order_by('order', 'created_at')
        else:
            members = TeamMember.objects.filter(is_active=True).order_by('order', 'created_at')
        
        serializer = self.get_serializer(members, many=True)
        return Response(serializer.data)

class StatisticViewSet(viewsets.ModelViewSet):
    queryset = Statistic.objects.filter(is_active=True)
    serializer_class = StatisticSerializer

    def get_queryset(self):
        return Statistic.objects.filter(is_active=True).order_by('order')

    def perform_destroy(self, instance):
        # Soft delete
        instance.is_active = False
        instance.save()

class CompanyInfoViewSet(viewsets.ModelViewSet):
    queryset = CompanyInfo.objects.filter(is_active=True)
    serializer_class = CompanyInfoSerializer

    def get_queryset(self):
        return CompanyInfo.objects.filter(is_active=True)

    def retrieve(self, request, *args, **kwargs):
        # Get by tab_type instead of pk
        tab_type = kwargs.get('pk')
        instance = get_object_or_404(CompanyInfo, tab_type=tab_type, is_active=True)
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def by_tab_type(self, request):
        tab_type = request.query_params.get('tab_type')
        if tab_type:
            instance = get_object_or_404(CompanyInfo, tab_type=tab_type, is_active=True)
            serializer = self.get_serializer(instance)
            return Response(serializer.data)
        return Response({"error": "tab_type parameter required"}, status=status.HTTP_400_BAD_REQUEST)

class TestimonialViewSet(viewsets.ModelViewSet):
    queryset = Testimonial.objects.filter(is_active=True)
    serializer_class = TestimonialSerializer

    def get_queryset(self):
        return Testimonial.objects.filter(is_active=True).order_by('-created_at')

    def perform_destroy(self, instance):
        # Soft delete
        instance.is_active = False
        instance.save()

    @action(detail=False, methods=['get'])
    def featured(self, request):
        # Get latest 3 testimonials
        testimonials = Testimonial.objects.filter(is_active=True).order_by('-created_at')[:3]
        serializer = self.get_serializer(testimonials, many=True)
        return Response(serializer.data);

# core/views.py
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from django.shortcuts import get_object_or_404
from .models import TeamMember, Statistic, CompanyInfo, Testimonial
from .serializers import (
    TeamMemberSerializer, 
    StatisticSerializer, 
    CompanyInfoSerializer, 
    TestimonialSerializer
)

class TeamMemberViewSet(viewsets.ModelViewSet):
    queryset = TeamMember.objects.filter(is_active=True)
    serializer_class = TeamMemberSerializer

    def get_queryset(self):
        return TeamMember.objects.filter(is_active=True).order_by('order', 'created_at')

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save()

    @action(detail=False, methods=['get'])
    def all_members(self, request):
        if request.user.is_staff:
            members = TeamMember.objects.all().order_by('order', 'created_at')
        else:
            members = TeamMember.objects.filter(is_active=True).order_by('order', 'created_at')
        serializer = self.get_serializer(members, many=True)
        return Response(serializer.data)

class StatisticViewSet(viewsets.ModelViewSet):
    queryset = Statistic.objects.filter(is_active=True)
    serializer_class = StatisticSerializer

    def get_queryset(self):
        return Statistic.objects.filter(is_active=True).order_by('order')

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save()

class CompanyInfoViewSet(viewsets.ModelViewSet):
    queryset = CompanyInfo.objects.filter(is_active=True)
    serializer_class = CompanyInfoSerializer

    def get_queryset(self):
        return CompanyInfo.objects.filter(is_active=True)

    def retrieve(self, request, *args, **kwargs):
        tab_type = kwargs.get('pk')
        instance = get_object_or_404(CompanyInfo, tab_type=tab_type, is_active=True)
        serializer = self.get_serializer(instance)
        return Response(serializer.data)

    @action(detail=False, methods=['get'])
    def by_tab_type(self, request):
        tab_type = request.query_params.get('tab_type')
        if tab_type:
            instance = get_object_or_404(CompanyInfo, tab_type=tab_type, is_active=True)
            serializer = self.get_serializer(instance)
            return Response(serializer.data)
        return Response({"error": "tab_type parameter required"}, status=status.HTTP_400_BAD_REQUEST)

class TestimonialViewSet(viewsets.ModelViewSet):
    queryset = Testimonial.objects.filter(is_active=True)
    serializer_class = TestimonialSerializer

    def get_queryset(self):
        return Testimonial.objects.filter(is_active=True).order_by('-created_at')

    def perform_destroy(self, instance):
        instance.is_active = False
        instance.save()

    @action(detail=False, methods=['get'])
    def featured(self, request):
        testimonials = Testimonial.objects.filter(is_active=True).order_by('-created_at')[:3]
        serializer = self.get_serializer(testimonials, many=True)
        return Response(serializer.data)