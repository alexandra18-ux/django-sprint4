from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.generic.base import HttpResponseNotAllowed

from .forms import CommentForm, PostForm, ProfileEditForm
from .models import Category, Comment, Post

User = get_user_model()


def visible_posts():
    return Post.objects.filter(
        is_published=True,
        pub_date__lte=timezone.now(),
        category__is_published=True,
    )


def comment_count_func(posts):
    return posts.annotate(comment_count=Count("comment"))


def comments_of_post(post):
    return Comment.objects.filter(
        post=post,
    )


def index(request):
    posts = comment_count_func(visible_posts()).order_by("-pub_date", "-pk")
    page_obj = Paginator(posts, 10).get_page(request.GET.get("page"))
    return render(request, "blog/index.html", {"page_obj": page_obj})


def category_posts(request, category_slug):
    category = get_object_or_404(
        Category,
        slug=category_slug,
        is_published=True,
    )
    post_list = comment_count_func(
        visible_posts().filter(category=category)
    ).order_by(
        "-pub_date", "-pk"
    )

    return render(
        request,
        "blog/category.html",
        {"category": category, "page_obj": paginate_posts(request, post_list)},
    )


def post_detail(request, post_detail_id):
    posts = visible_posts()
    if request.user.is_authenticated:
        posts = posts | Post.objects.filter(author=request.user)
    post = get_object_or_404(posts, pk=post_detail_id)
    comments = comments_of_post(post)
    comment_form = CommentForm()
    return render(
        request,
        "blog/detail.html",
        {"post": post, "comments": comments, "form": comment_form},
    )


def profile(request, username):
    profile_user = get_object_or_404(User, username=username)
    posts = (
        Post.objects.all()
        if request.user == profile_user
        else visible_posts()
    )
    posts = comment_count_func(
        posts.filter(author=profile_user)
    ).order_by("-pub_date", "-pk")

    return render(
        request,
        "blog/profile.html",
        {
            "profile": profile_user,
            "page_obj": paginate_posts(request, posts),
        },
    )


@login_required(login_url="login")
def edit_profile(request):
    if request.method == "POST":
        form = ProfileEditForm(request.POST, instance=request.user)
        if form.is_valid():
            user = form.save()
            return redirect("blog:profile", username=user.username)
    else:
        form = ProfileEditForm(instance=request.user)
    return render(request, "blog/user.html", {"form": form})


def paginate_posts(request, posts):
    paginator = Paginator(posts, 10)
    return paginator.get_page(request.GET.get("page"))


@login_required(login_url="login")
def create(request, post_id=None):
    post = None
    if post_id is not None:
        post = get_object_or_404(Post, pk=post_id)
        if request.user != post.author:
            return redirect("blog:post_detail", post_detail_id=post.pk)
    if request.method == "POST":
        form = PostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            saved_post = form.save(commit=False)
            saved_post.author = request.user
            saved_post.save()
            if post_id is not None:
                return redirect("blog:post_detail", post_detail_id=saved_post.pk)
            return redirect("blog:profile", username=request.user.username)
    else:
        form = PostForm(instance=post)
    return render(request, "blog/create.html", {"form": form, "post": post})


@login_required
def delete_post(request, post_id):
    post = get_object_or_404(Post, pk=post_id, author=request.user)
    form = PostForm(instance=post)
    if request.method == "POST":
        post.delete()
        return redirect("blog:profile", username=request.user.username)
    form = PostForm(instance=post)
    return render(request, "blog/create.html", {"form": form, "post": post})


@login_required(login_url="login")
def add_comment(request, post_id, comment_id=None):
    post = get_object_or_404(visible_posts(), pk=post_id)
    comment = None
    if comment_id is not None:
        comment = get_object_or_404(
            Comment,
            pk=comment_id,
            post=post,
            author=request.user,
        )
    if request.method == "POST":
        form = CommentForm(request.POST, instance=comment)
        if form.is_valid():
            if comment is None:
                comment = form.save(commit=False)
                comment.post = post
                comment.author = request.user
                comment.save()
            else:
                form.save()
            return redirect("blog:post_detail", post_detail_id=post.pk)
    elif request.method == "GET" and comment is not None:
        form = CommentForm(instance=comment)
    else:
        allowed_methods = ["GET", "POST"] if comment is not None else ["POST"]
        return HttpResponseNotAllowed(allowed_methods)
    if comment is not None:
        return render(
            request,
            "blog/comment.html",
            {"form": form, "comment": comment}
        )
    return render(
        request,
        "blog/detail.html",
        {"post": post, "comments": comments_of_post(post), "form": form},
    )


@login_required(login_url="login")
def delete_comment(request, post_id, comment_id):
    post = get_object_or_404(Post, pk=post_id)
    comment = get_object_or_404(
        Comment,
        pk=comment_id,
        post=post,
        author=request.user
    )
    if request.method == "POST":
        comment.delete()
        return redirect("blog:post_detail", post_detail_id=post.pk)
    return render(
        request,
        "blog/comment.html",
        {"comment": comment},
    )
