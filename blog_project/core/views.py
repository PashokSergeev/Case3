from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LogoutView
from django.contrib.auth.models import User
from django.db.models import Q
from .models import Post, Follow, Tag, Comment, PostAccessRequest
from .forms import PostForm, CommentForm


def _save_tags(post, tags_str):
    if tags_str:
        post.tags.clear()
        for name in tags_str.split(','):
            name = name.strip()
            if name:
                tag, _ = Tag.objects.get_or_create(name=name)
                post.tags.add(tag)


def register(request):
    if request.method == 'POST':
        form = UserCreationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            return redirect('feed')
    else:
        form = UserCreationForm()
    return render(request, 'core/register.html', {'form': form})


def user_login(request):
    if request.method == 'POST':
        username = request.POST.get('username', '')
        password = request.POST.get('password', '')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('feed')
    return render(request, 'core/login.html')


@login_required
def create_post(request):
    if request.method == 'POST':
        form = PostForm(request.POST)
        if form.is_valid():
            post = form.save(commit=False)
            post.author = request.user
            post.save()
            _save_tags(post, request.POST.get('tags_input', ''))
            return redirect('post_detail', pk=post.pk)
    else:
        form = PostForm()
    return render(request, 'core/post_form.html', {'form': form, 'title': 'Создать пост'})


@login_required
def edit_post(request, pk):
    post = get_object_or_404(Post, pk=pk, author=request.user)
    if request.method == 'POST':
        form = PostForm(request.POST, instance=post)
        if form.is_valid():
            post = form.save()
            _save_tags(post, request.POST.get('tags_input', ''))
            return redirect('post_detail', pk=post.pk)
    else:
        form = PostForm(instance=post)
        form.fields['tags_input'].initial = ', '.join(post.tags.values_list('name', flat=True))
    return render(request, 'core/post_form.html', {'form': form, 'title': 'Редактировать пост'})


@login_required
def delete_post(request, pk):
    post = get_object_or_404(Post, pk=pk, author=request.user)
    if request.method == 'POST':
        post.delete()
        return redirect('feed')
    return render(request, 'core/post_confirm_delete.html', {'post': post})


@login_required
def toggle_follow(request, user_id):
    target = get_object_or_404(User, id=user_id)
    if request.user == target:
        return redirect('feed')
    
    redirect_to = request.GET.get('next', 'feed')
    post_id = request.GET.get('post')
    author_id = request.GET.get('author_id')
    
    _, created = Follow.objects.get_or_create(follower=request.user, following=target)
    if not created:
        Follow.objects.filter(follower=request.user, following=target).delete()
    
    if redirect_to == 'post_detail' and post_id:
        return redirect('post_detail', pk=post_id)
    elif redirect_to == 'author_posts' and author_id:
        return redirect('author_posts', author_id=author_id)
    elif redirect_to == 'public_posts':
        return redirect('public_posts')
    
    return redirect('feed')


@login_required
def feed(request):
    followed_ids = set(request.user.following.values_list('following_id', flat=True))
    author_filter = Q(author=request.user)
    if followed_ids:
        author_filter |= Q(author_id__in=followed_ids)
        
    posts = Post.objects.filter(
        Q(visibility='public') | Q(visibility='request_only'),
        author_filter
    ).select_related('author').prefetch_related('tags', 'access_requests').order_by('-created_at')
    
    posts_with_access = []
    for post in posts:
        has_access = (
            post.visibility == 'public' or
            post.author == request.user or
            post.access_requests.filter(user=request.user, approved=True).exists()
        )
        posts_with_access.append({'post': post, 'has_access': has_access})
    
    return render(request, 'core/feed.html', {
        'posts_with_access': posts_with_access,
        'followed_ids': followed_ids,
    })


def public_posts(request):
    posts = Post.objects.filter(
        Q(visibility='public') | Q(visibility='request_only')
    ).select_related('author').prefetch_related('tags', 'access_requests')
    
    followed_ids = set()
    if request.user.is_authenticated:
        followed_ids = set(request.user.following.values_list('following_id', flat=True))
    
    tag = request.GET.get('tag', '').strip()
    if tag:
        posts = posts.filter(tags__name=tag)
    
    valid_sorts = ['-created_at', 'created_at', 'title', '-title']
    sort = request.GET.get('sort', '-created_at')
    if sort not in valid_sorts:
        sort = '-created_at'
    posts = posts.order_by(sort)
    
    posts_with_access = []
    for post in posts:
        has_access = (
            post.visibility == 'public' or
            post.author == request.user or
            (request.user.is_authenticated and 
             post.access_requests.filter(user=request.user, approved=True).exists())
        )
        posts_with_access.append({'post': post, 'has_access': has_access})
    
    return render(request, 'core/public_posts.html', {
        'posts_with_access': posts_with_access,
        'current_tag': tag if tag else None,
        'followed_ids': followed_ids,
    })


def author_posts(request, author_id):
    author = get_object_or_404(User, id=author_id)
    posts = Post.objects.filter(author=author).select_related('author').prefetch_related('tags', 'access_requests')
    
    if request.user.is_authenticated:
        if request.user == author:
            # Автор видит все свои посты
            posts = posts.filter(Q(visibility='public') | Q(visibility='request_only'))
        else:
            # Читатели: публичные + одобренные запросы
            approved_ids = PostAccessRequest.objects.filter(
                user=request.user, approved=True
            ).values_list('post_id', flat=True)
            posts = posts.filter(Q(visibility='public') | Q(id__in=approved_ids))
    else:
        posts = posts.filter(visibility='public')
        
    posts = posts.distinct().order_by('-created_at')
    
    followed_ids = set()
    if request.user.is_authenticated:
        followed_ids = set(request.user.following.values_list('following_id', flat=True))
    
    posts_with_access = []
    for post in posts:
        has_access = (
            post.visibility == 'public' or
            post.author == request.user or
            (request.user.is_authenticated and 
             post.access_requests.filter(user=request.user, approved=True).exists())
        )
        posts_with_access.append({'post': post, 'has_access': has_access})
    
    stats = {
        'total_posts': author.posts.count(),
        'public_posts': author.posts.filter(visibility='public').count(),
        'followers_count': author.followers.count(),
        'is_following': request.user.is_authenticated and 
                        request.user.following.filter(following_id=author.pk).exists(),
    }
    
    return render(request, 'core/author_posts.html', {
        'author': author,
        'posts_with_access': posts_with_access,
        'followed_ids': followed_ids,
        'stats': stats,
        'is_own_profile': request.user == author,
    })


@login_required
def my_posts(request):
    return redirect('author_posts', author_id=request.user.id)


@login_required
def request_access(request, pk):
    post = get_object_or_404(Post, pk=pk)
    if post.visibility == 'request_only':
        PostAccessRequest.objects.get_or_create(post=post, user=request.user)
    return redirect('post_detail', pk=pk)


@login_required
def approve_access(request, req_id):
    req = get_object_or_404(PostAccessRequest, pk=req_id, post__author=request.user)
    req.approved = True
    req.save()
    return redirect('post_detail', pk=req.post.pk)


def post_detail(request, pk):
    post = get_object_or_404(
        Post.objects.select_related('author').prefetch_related('tags', 'author__followers', 'access_requests'),
        pk=pk
    )
    
    has_approved_access = False
    has_pending_request = False
    
    if request.user.is_authenticated:
        if post.author == request.user:
            has_approved_access = True
        elif post.visibility == 'request_only':
            access_req = post.access_requests.filter(user=request.user).first()
            if access_req:
                has_approved_access = access_req.approved
                has_pending_request = not access_req.approved
    
    can_view_content = (
        post.visibility == 'public' or
        has_approved_access or
        post.author == request.user
    )
    
    if request.method == 'POST' and request.user.is_authenticated and can_view_content:
        form = CommentForm(request.POST)
        if form.is_valid():
            comment = form.save(commit=False)
            comment.post = post
            comment.author = request.user
            comment.save()
            return redirect('post_detail', pk=pk)
    else:
        form = CommentForm()
    
    pending_requests = None
    if post.author == request.user and post.visibility == 'request_only':
        pending_requests = post.access_requests.filter(approved=False).select_related('user')
    
    return render(request, 'core/post_detail.html', {
        'post': post,
        'comments': post.comments.select_related('author').order_by('-created_at') if can_view_content else [],
        'form': form,
        'is_author': post.author == request.user,
        'can_view_content': can_view_content,
        'has_approved_access': has_approved_access,
        'has_pending_request': has_pending_request,
        'pending_requests': pending_requests,
        'is_following_author': request.user.is_authenticated and 
                               request.user.following.filter(following_id=post.author.pk).exists(),
    })