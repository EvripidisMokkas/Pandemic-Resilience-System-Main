from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib import messages
from django.urls import reverse_lazy, reverse
from django.views.generic.edit import CreateView
from django.http import HttpResponseRedirect
import uuid
from django.utils import timezone

from .forms import UserRegistrationForm, UserProfileForm, UserEditForm
from .models import Role, User


class RegisterView(CreateView):
    """View for user registration"""
    form_class = UserRegistrationForm
    template_name = 'registration/register.html'
    success_url = reverse_lazy('login')
    
    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['roles'] = Role.objects.all()
        return context
    
    def form_valid(self, form):
        # Save the user
        user = form.save()
        messages.success(self.request, 'Your account has been created successfully. You can now log in.')
        return redirect(self.success_url)


@login_required
def profile_update(request):
    """View for updating user profile"""
    if request.method == 'POST':
        form = UserProfileForm(request.POST, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, 'Your profile has been updated successfully.')
            return redirect('dashboard:home')
    else:
        form = UserProfileForm(instance=request.user)
    
    return render(request, 'users/profile_update.html', {'form': form})


@login_required
def user_management(request):
    """View for managing users (admin only)"""
    # Check if user has permission to manage users
    if not request.user.has_perm('users.view_user'):
        messages.error(request, 'You do not have permission to access this page.')
        return redirect('dashboard:home')
    
    # Get all users and roles
    users = User.objects.all().select_related('role')
    roles = Role.objects.all()
    
    context = {
        'users': users,
        'roles': roles,
        'title': 'User Management'
    }
    
    return render(request, 'users/user_management.html', context)


@login_required
@permission_required('users.change_user', raise_exception=True)
def edit_user(request, user_id):
    """View for editing a user"""
    user_to_edit = get_object_or_404(User, id=user_id)
    
    if request.method == 'POST':
        form = UserEditForm(request.POST, instance=user_to_edit)
        if form.is_valid():
            form.save()
            messages.success(request, f'User {user_to_edit.full_name} has been updated successfully.')
            return redirect('accounts:user_management')
    else:
        form = UserEditForm(instance=user_to_edit)
    
    roles = Role.objects.all()
    
    context = {
        'form': form,
        'user_to_edit': user_to_edit,
        'roles': roles,
        'title': f'Edit User: {user_to_edit.full_name}'
    }
    
    return render(request, 'users/edit_user.html', context)


@login_required
@permission_required('users.change_user', raise_exception=True)
def toggle_user_status(request, user_id):
    """View for activating/deactivating a user"""
    user_to_toggle = get_object_or_404(User, id=user_id)
    action = request.GET.get('action', '')
    
    # Prevent self-deactivation
    if user_to_toggle == request.user:
        messages.error(request, 'You cannot change your own status.')
        return redirect('accounts:user_management')
    
    if action == 'activate':
        user_to_toggle.is_active = True
        status_message = 'activated'
    elif action == 'deactivate':
        user_to_toggle.is_active = False
        status_message = 'deactivated'
    else:
        messages.error(request, 'Invalid action specified.')
        return redirect('accounts:user_management')
    
    user_to_toggle.save()
    messages.success(request, f'User {user_to_toggle.full_name} has been {status_message} successfully.')
    return redirect('accounts:user_management')


@login_required
@permission_required('users.change_user', raise_exception=True)
def reset_user_password(request, user_id):
    """View for resetting a user's password"""
    user_to_reset = get_object_or_404(User, id=user_id)
    
    # Generate a random temporary password
    temp_password = uuid.uuid4().hex[:8]  # 8 character random password
    
    user_to_reset.set_password(temp_password)
    user_to_reset.save()
    
    # In a real system, this would typically send an email with the temporary password
    # For now, we'll just display it in a message
    messages.success(
        request, 
        f'Password for {user_to_reset.full_name} has been reset. Temporary password: {temp_password}'
    )
    
    return redirect('accounts:user_management')
