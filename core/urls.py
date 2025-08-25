from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from rest_framework.routers import DefaultRouter

# Import views
from users.views import (
    DepartmentsViewSet, DepartmentContentsViewSet, DepartmentMembersViewSet,
    DepartmentReportsViewSet, DepartmentAssetsViewSet, DepartmentOrderViewSet,
    BookViewSet, CommentViewSet, TeamMemberViewSet, StatisticViewSet,
    CompanyInfoViewSet, TestimonialViewSet, UserProfileView,
    DepartmentContentsByDepartment, DepartmentContentsByName,
    DepartmentMembersByDepartment, DepartmentMembersByMembershipNumber,
    DepartmentReportsByDepartment, DepartmentReportsByType,
    DepartmentAssetsByDepartment, DepartmentAssetsByName,
    DepartmentOrderByDepartment, DepartmentOrderByStatus, DepartmentOrderByTitle,
    HeaderImageListCreateAPIView, HeaderImageRetrieveUpdateDestroyAPIView,
    ContactListCreateAPIView, ContactRetrieveUpdateDestroyAPIView,
    MessageListCreateAPIView, MessageRetrieveUpdateDestroyAPIView,
    AfricasTalkingSMSCallbackAPIView, AnnouncementsListCreateAPIView,
    AnnouncementsDetailAPIView, TimetableListCreateAPIView,
    TimetableDetailAPIView, TimetableDownloadAPIView
)

# ✅ Declare router ONCE
router = DefaultRouter()
router.register(r'api/departments', DepartmentsViewSet, basename='departments')
router.register(r'api/department-contents', DepartmentContentsViewSet, basename='department-contents')
router.register(r'api/department-members', DepartmentMembersViewSet, basename='department-members')
router.register(r'api/department-reports', DepartmentReportsViewSet, basename='department-reports')
router.register(r'api/department-assets', DepartmentAssetsViewSet, basename='department-assets')
router.register(r'api/department-orders', DepartmentOrderViewSet, basename='department-order')

router.register(r'books', BookViewSet, basename='book')
router.register(r'comments', CommentViewSet, basename='comment')
router.register(r'team-members', TeamMemberViewSet)
router.register(r'statistics', StatisticViewSet)
router.register(r'company-info', CompanyInfoViewSet)
router.register(r'testimonials', TestimonialViewSet)

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/auth/', include('users.urls')),
    path('', include('videoconference_app.urls')),

    # Contacts & Messages
    path('contacts/', ContactListCreateAPIView.as_view(), name='contact-list-create'),
    path('contacts/<int:pk>/', ContactRetrieveUpdateDestroyAPIView.as_view(), name='contact-detail'),
    path('messages/', MessageListCreateAPIView.as_view(), name='message-list-create'),
    path('messages/<int:pk>/', MessageRetrieveUpdateDestroyAPIView.as_view(), name='message-detail'),
    path('sms/callback/', AfricasTalkingSMSCallbackAPIView.as_view(), name='sms-callback'),

    # Announcements
    path('announcements/', AnnouncementsListCreateAPIView.as_view(), name='announcements-list-create'),
    path('announcements/<int:pk>/', AnnouncementsDetailAPIView.as_view(), name='announcements-detail'),

    # Timetables
    path('timetables/', TimetableListCreateAPIView.as_view(), name='timetable-list-create'),
    path('timetables/<int:pk>/', TimetableDetailAPIView.as_view(), name='timetable-detail'),
    path('timetables/<int:pk>/download/', TimetableDownloadAPIView.as_view(), name='timetable-download'),

    # User profile
    path('users/me/', UserProfileView.as_view(), name='user_profile'),

    # Department-specific endpoints (✅ removed duplicates)
    path('api/departments/<int:department_id>/contents/', DepartmentContentsByDepartment.as_view(), name='department-contents-list'),
    path('api/departments/by-name/<str:department_name>/contents/', DepartmentContentsByName.as_view(), name='department-contents-by-name'),

    path('api/departments/<int:department_id>/members/', DepartmentMembersByDepartment.as_view(), name='department-members-list'),
    path('api/members/by-number/<str:membership_number>/', DepartmentMembersByMembershipNumber.as_view(), name='department-members-by-number'),

    path('api/departments/<int:department_id>/reports/', DepartmentReportsByDepartment.as_view(), name='department-reports-list'),
    path('api/reports/by-type/<str:report_type>/', DepartmentReportsByType.as_view(), name='department-reports-by-type'),

    path('api/departments/<int:department_id>/assets/', DepartmentAssetsByDepartment.as_view(), name='department-assets-list'),
    path('api/assets/by-name/<str:asset_name>/', DepartmentAssetsByName.as_view(), name='department-assets-by-name'),

    path('api/department-orders/department/<int:department_id>/', DepartmentOrderByDepartment.as_view(), name='department-orders-by-department'),
    path('api/department-orders/status/<str:status>/', DepartmentOrderByStatus.as_view(), name='department-orders-by-status'),
    path('api/department-orders/title/<str:title>/', DepartmentOrderByTitle.as_view(), name='department-orders-by-title'),

    # Header Images
    path('api/header-images/', HeaderImageListCreateAPIView.as_view(), name='header-image-list-create'),
    path('api/header-images/<int:pk>/', HeaderImageRetrieveUpdateDestroyAPIView.as_view(), name='header-image-detail'),

    # Include DRF Router
    path('', include(router.urls)),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
