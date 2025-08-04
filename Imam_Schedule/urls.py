from django.urls import path
from . import views
from django.contrib.auth import views as auth_views 
from django.conf import settings
from django.conf.urls.static import static


urlpatterns = [
    path("", views.index, name="index"),
    path('home_admin/', views.home_admin, name='home_admin'),
    path('view_imam/', views.view_imam, name='view_imam'),
    path('add_imam/', views.add_imam, name='add_imam'),
    path('update_imam/<str:imam_id>', views.update_imam, name='update_imam'),
    path('update_imam/updatedata_imam/<str:imam_id>', views.updatedata_imam, name='updatedata_imam'),
    path('delete_imam/<int:imam_id>/', views.delete_imam, name='delete_imam'),
    path('login/', views.login_imam, name='login'),
    path('add_khutbah/', views.add_khutbah, name='add_khutbah'),
    path('view_badal/', views.view_badal, name='view_badal'),
    path('add_badal/', views.add_badal, name='add_badal'),
    path('update_badal/<str:badal_id>', views.update_badal, name='update_badal'),
    path('update_badal/updatedata_badal/<str:badal_id>', views.updatedata_badal, name='updatedata_badal'),
    path('delete_badal/<int:badal_id>/', views.delete_badal, name='delete_badal'),
    path('imam_schedule', views.imam_schedule, name='imam_schedule'),
    path('home_imam/', views.home_imam, name='home_imam'),
    path('my_schedule/', views.my_schedule, name='my_schedule'),
    path("attend/<int:schedule_id>/", views.mark_attendance, name="mark_attendance"),
    path("attendance/week/<str:week>", views.weekly_report, name="weekly_report"),
    path("attendance/", views.attendance_reports, name="attendance_reports"),
    path('request_replacement/', views.request_replacement, name='request_replacement'),
    path('information_page', views.information_page, name='information_page'),
    path('accept_request/<int:req_id>/', views.accept_request, name='accept_request'),
    path('decline_request/<int:req_id>/', views.decline_request, name='decline_request'),
    path('request-swap/', views.request_swap, name='request_swap'),
    path('respond-swap/<int:req_id>/', views.respond_swap_request, name='respond_swap_request'),
    path('imam_profile', views.imam_profile, name='imam_profile'),
    path('imam_bio', views.imam_bio, name='imam_bio'),
    path('user_prayer_schedule', views.user_prayer_schedule, name='user_prayer_schedule'),
    path('user_khutbah', views.user_khutbah, name='user_khutbah'),
] 
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
