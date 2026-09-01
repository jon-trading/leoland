from django import forms
from .models import Suggestion

class SuggestionForm(forms.ModelForm):
    class Meta:
        model = Suggestion
        fields = ['title', 'description', 'category']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Short title for the idea'}),
            'description': forms.Textarea(attrs={
                'class': 'form-control',
                'rows': 6,
                'placeholder': 'Describe the improvement, why it helps (e.g. for timetables, neurodiverse use, Leo\'s workflow), any examples from the mainline data or league tables...'
            }),
            'category': forms.Select(attrs={'class': 'form-control'}),
        }
        labels = {
            'description': 'Details / Suggested change',
        }
