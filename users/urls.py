from django.urls import path
from django.contrib.auth import views as auth_views
from . import views

app_name = 'accounts'

urlpatterns = [
    path('register/', views.RegisterView.as_view(), name='register'),
    path('login/', auth_views.LoginView.as_view(), name='login'),
    path('logout/', auth_views.LogoutView.as_view(next_page='login'), name='logout'),
    path('profile/update/', views.profile_update, name='profile_update'),
    path('management/', views.user_management, name='user_management'),
    path('management/edit/<int:user_id>/', views.edit_user, name='edit_user'),
    path('management/toggle-status/<int:user_id>/', views.toggle_user_status, name='toggle_user_status'),
    path('management/reset-password/<int:user_id>/', views.reset_user_password, name='reset_user_password'),
]
