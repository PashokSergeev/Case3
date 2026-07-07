from django import forms
from .models import Post, Comment

class PostForm(forms.ModelForm):
    tags_input = forms.CharField(
        required=False, label='Теги',
        help_text='Введите теги через запятую (напр.: python, django)'
    )
    class Meta:
        model = Post
        fields = ['title', 'content', 'visibility']

class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ['content']
        widgets = {'content': forms.Textarea(attrs={'rows': 3, 'placeholder': 'Ваш комментарий...' })}