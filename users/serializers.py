from rest_framework import serializers
from django.contrib.auth import get_user_model
from .models import UserProfile
from django.contrib.auth.password_validation import validate_password

User = get_user_model()

class UserRegistrationSerializer(serializers.ModelSerializer):
    username = None
    password = serializers.CharField(write_only=True, required=True, validators=[validate_password])
    password2= serializers.CharField(write_only=True, required=True)

    class Meta:
        model = User
        fields = ( 'email', 'password', 'password2','first_name', 'last_name', )
        extra_kwargs = {
            'email': {'required': True, 'allow_blank': False},
            'first_name': {'required': True, 'allow_blank': False},
            'last_name': {'required': True, 'allow_blank': False},
           ' password':{'write_only': True, 'required': True, 'validators': [validate_password]},
        }

    def validate(self, attrs):
        if attrs['password'] != attrs['password2']:
            raise serializers.ValidationError("Passwords do not match.")
        return attrs

    def create(self, validated_data):
        validated_data.pop('password2')
        user = User.objects.create_user(**validated_data)
        UserProfile.objects.create(user=user)  # Create a UserProfile instance
        return user

class UserProfileSerializer(serializers.ModelSerializer):
    profile_completion_percentage = serializers.ReadOnlyField(source='profile.profile_completion_percentage')
    is_profile_complete = serializers.ReadOnlyField(source='profile.is_profile_complete')
    full_name = serializers.ReadOnlyField(source='get_full_name')
    class Meta:
        model = User
        fields = (
            'id', 'email', 'first_name','role', 'last_name', 'full_name',
             'bio', 'profile_picture',
            'is_newsletter_subscribed','website_url',
            'github_url', 'linkedin_url',
            'profile_completion_percentage', 'is_profile_complete'
        )
        read_only_fields = ('id', 'email', 'profile_completion_percentage', 'is_profile_complete')

class UserUpdateSerializer(serializers.ModelSerializer):
    class Meta :
        model = User
        fields = ('first_name', 'last_name', 'bio', 'profile_picture', 'is_newsletter_subscribed', 'website_url', 'github_url', 'linkedin_url')
        read_only_fields = ('id','email','created_at','updated_at', 'profile_completion_percentage', 'is_profile_complete')
    def update(self, instance, validated_data):
        user = super().update(instance, validated_data)
        # Recalculate profile completion
        user.profile.calculate_completion_percentage()
        return user


from rest_framework import serializers

class PasswordResetRequestSerializer(serializers.Serializer):
    email = serializers.EmailField(required=True)

class PasswordResetConfirmSerializer(serializers.Serializer):
    token = serializers.CharField(required=True)
    uid = serializers.CharField(required=True)
    new_password = serializers.CharField(required=True, write_only=True)
    new_password_confirm = serializers.CharField(required=True, write_only=True)

    def validate(self, attrs):
        if attrs['new_password'] != attrs['new_password_confirm']:
            raise serializers.ValidationError("Passwords do not match.")
        return attrs

class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(required=True, write_only=True)
    new_password = serializers.CharField(required=True, write_only=True)
    new_password_confirm = serializers.CharField(required=True, write_only=True)

    def validate(self, attrs):
        if attrs['new_password'] != attrs['new_password_confirm']:
            raise serializers.ValidationError("Passwords do not match.")
        return attrs
# ===========================REST CODES ===========================
from .models import Comment

class CommentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Comment
        fields = ('id', 'content', 'created_at')  # only expose content and timestamp
        read_only_fields = ('id', 'created_at')

from rest_framework import serializers
from .models import Message
from django.contrib.auth import get_user_model



from rest_framework import serializers
from .models import Contact, Message

class ContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = Contact
        fields = ['id', 'phone_number', 'name', 'is_active','email','role']

from rest_framework import serializers
from .models import Message

class MessageSerializer(serializers.ModelSerializer):
    # Remove the recipient field since we're sending to all contacts
    class Meta:
        model = Message
        fields = ['id', 'sender', 'content', 'status', 'created_at']
        read_only_fields = ['status', 'created_at', 'sender']

    def create(self, validated_data):
        request = self.context.get('request')
        validated_data['sender'] = request.user if request.user.is_authenticated else None

        message = Message.objects.create(**validated_data)
        success = message.send_bulk_sms()  # Changed from send_sms() to send_bulk_sms()

        if not success:
            raise serializers.ValidationError(
                "Failed to send to some or all recipients. Check message status."
            )

        return message
    # ==================================the rest models===============
    from rest_framework import serializers
from .models import Announcements, Timetable

class AnnouncementsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Announcements
        fields = ['id', 'date', 'title', 'content']

from rest_framework import serializers
from .models import Timetable

class TimetableSerializer(serializers.ModelSerializer):
    class Meta:
        model = Timetable
        fields = ['id', 'date', 'title', 'document']
        read_only_fields = ['date']

    # Optional: validate file size/type here if needed
from rest_framework import serializers
from .models import Department, DepartmentContent  # Updated import names

class DepartmentSerializer(serializers.ModelSerializer):  # Changed to singular
    class Meta:
        model = Department  # Updated model reference
        fields = ['id', 'department_name', 'date_created', 'last_modified']  # Added last_modified


class DepartmentContentSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(
        source='department.department_name',
        read_only=True
    )

    class Meta:
        model = DepartmentContent
        fields = '__all__'
        extra_kwargs = {
            'department': {'write_only': True}  # Optional: hide in responses
        }

from rest_framework import serializers
from .models import DepartmentMembers

class DepartmentMembersSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source='department.department_name', read_only=True)

    class Meta:
        model = DepartmentMembers
        fields = [
            'id',
            'department',
            'department_name',
            'full_name',
            'mobile_number',
            'email',
            'baptism_status',
            'marital_status',
            'membership_number',
            'created_at',
            'last_modified'
        ]
        extra_kwargs = {
            'department': {'required': True},
            'membership_number': {'required': True}
        }


from .models import DepartmentReport
class DepartmentReportSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source='department.department_name', read_only=True)

    class Meta:
        model = DepartmentReport
        fields = [
            'id',
            'department',
            'department_name',
            'title',
            'report_type',
            'report_date',
            'description',
            'file_upload',
            'created_at',
            'last_modified'
        ]
        extra_kwargs = {
            'department': {'required': True},
            'title': {'required': True},
            'report_type': {'required': True},
            'report_date': {'required': True}
        }

    def validate(self, data):
        errors = {}
        if 'department' not in data:
            errors['department'] = "This field is required"
        if 'title' not in data:
            errors['title'] = "This field is required"
        if 'report_type' not in data:
            errors['report_type'] = "This field is required"
        if 'report_date' not in data:
            errors['report_date'] = "This field is required"

        if errors:
            raise serializers.ValidationError(errors)

        return data


from .models import DepartmentAssets
class DepartmentAssetsSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source='department.department_name', read_only=True)

    class Meta:
        model = DepartmentAssets
        fields = "__all__"
        extra_kwargs = {
            'department': {'required': True},
            'totalNumberOfAssets': {'required': True}
        }





from .models import DepartmentOrder
from rest_framework import serializers
from .models import DepartmentOrder

class DepartmentOrderSerializer(serializers.ModelSerializer):
    department_name = serializers.CharField(source='department.department_name', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = DepartmentOrder
        fields = [
            'id',
            'department',
            'department_name',
            'title',
            'dateCreated',
            'dateToImplement',
            'howToImplement',
            'Requirements',
            'costToImplement',
            'status',
            'status_display',
            'created_at',
            'last_modified'
        ]
        extra_kwargs = {
            'department': {'required': True},
            'title': {
                'required': True,
                'min_length': 3,
                'error_messages': {
                    'min_length': 'Title must be at least 3 characters long.'
                }
            },
            'dateToImplement': {'required': True},
            'howToImplement': {'required': True},
            'Requirements': {'required': True},
            'costToImplement': {
                'required': True,
                'min_value': 0,
                'error_messages': {
                    'min_value': 'Cost cannot be negative.'
                }
            }
        }

    def validate(self, data):
        """
        Custom validation for order data
        """
        if 'dateToImplement' in data and 'dateCreated' in data:
            if data['dateToImplement'] < data['dateCreated']:
                raise serializers.ValidationError(
                    "Implementation date cannot be before creation date"
                )
        return data


    # ===============================HEADER IMAGE======================
    from rest_framework import serializers
from .models import HeaderImage
import os

class HeaderImageSerializer(serializers.ModelSerializer):
    image_url = serializers.SerializerMethodField()
    filename = serializers.SerializerMethodField()

    class Meta:
        model = HeaderImage
        fields = [
            'id', 'title', 'description', 'image',
            'image_url', 'filename', 'created_at', 'updated_at'
        ]
        read_only_fields = [
            'id', 'image_url', 'filename', 'created_at', 'updated_at'
        ]

    def get_image_url(self, obj):
        if obj.image and hasattr(obj.image, 'url'):
            request = self.context.get('request')
            if request:
                return request.build_absolute_uri(obj.image.url)
            return obj.image.url
        return None

    def get_filename(self, obj):
        if obj.image:
            return os.path.basename(obj.image.name)
        return None
    
# ======================BOOKS====================
from .models import Book

class BookSerializer(serializers.ModelSerializer):
    class Meta:
        model = Book
        fields = ["id", "title", "book_file", "date_uploaded"]


# ============================ABOUT US=======================
from rest_framework import serializers
from .models import TeamMember, Statistic, CompanyInfo, Testimonial

class TeamMemberSerializer(serializers.ModelSerializer):
    class Meta:
        model = TeamMember
        fields = '__all__'

class StatisticSerializer(serializers.ModelSerializer):
    class Meta:
        model = Statistic
        fields = '__all__'

class CompanyInfoSerializer(serializers.ModelSerializer):
    class Meta:
        model = CompanyInfo
        fields = '__all__'

class TestimonialSerializer(serializers.ModelSerializer):
    class Meta:
        model = Testimonial
        fields = '__all__'