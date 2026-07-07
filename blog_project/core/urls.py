# core/urls.py
from django.urls import path
from django.contrib.auth.views import LogoutView
from . import views

urlpatterns = [
    path('', views.feed, name='feed'),
    path('register/', views.register, name='register'),
    path('login/', views.user_login, name='login'),
    path('logout/', LogoutView.as_view(next_page='login'), name='logout'),
    path('public/', views.public_posts, name='public_posts'),
    path('author/<int:author_id>/', views.author_posts, name='author_posts'),  
    path('my-posts/', views.my_posts, name='my_posts'),  
    path('post/new/', views.create_post, name='post_create'),
    path('post/<int:pk>/', views.post_detail, name='post_detail'),
    path('post/<int:pk>/edit/', views.edit_post, name='post_edit'),
    path('post/<int:pk>/delete/', views.delete_post, name='post_delete'),
    path('follow/<int:user_id>/', views.toggle_follow, name='toggle_follow'),
    path('post/<int:pk>/request/', views.request_access, name='request_access'),
    path('access/<int:req_id>/approve/', views.approve_access, name='approve_access'),
]