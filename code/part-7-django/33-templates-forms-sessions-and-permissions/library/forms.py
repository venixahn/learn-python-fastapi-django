from django import forms


class BookTextField(forms.CharField):
    def validate(self, value):
        super().validate(value)
        if not value.strip():
            raise forms.ValidationError("Enter a nonblank value.", code="blank")
        try:
            value.encode("utf-8")
        except UnicodeEncodeError as error:
            raise forms.ValidationError("Enter valid Unicode text.", code="unicode") from error


class BookForm(forms.Form):
    isbn = BookTextField(label="ISBN", strip=False)
    title = BookTextField(strip=False)
    author = BookTextField(strip=False)
