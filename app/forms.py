import re
from flask import current_app
from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField
from wtforms import (
    BooleanField,
    DateTimeLocalField,
    FloatField,
    IntegerField,
    PasswordField,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
try:
    from wtforms import SelectChoice
except ImportError:  # WTForms 3.2.x PyPI releases use (value, label) tuples
    SelectChoice = None
from wtforms.validators import (
    DataRequired,
    Email,
    EqualTo,
    Length,
    NumberRange,
    Optional,
    ValidationError,
)


def make_choices(pairs):
    """Return WTForms SelectChoice objects when available, else (value, label) tuples."""
    if SelectChoice is not None:
        return [SelectChoice(val, label) for val, label in pairs]
    return list(pairs)


class LoginForm(FlaskForm):
    identifier = StringField(
        "Email or USN",
        validators=[DataRequired(message="Enter your RVCE email or USN.")],
    )
    password = PasswordField(
        "Password",
        validators=[DataRequired(message="Enter your password.")],
    )
    remember_me = BooleanField("Remember me")
    submit = SubmitField("Sign In")


class RegisterForm(FlaskForm):
    name = StringField(
        "Full Name",
        validators=[DataRequired(), Length(min=2, max=120)],
    )
    usn = StringField(
        "USN",
        validators=[DataRequired(), Length(min=5, max=20)],
    )
    department = SelectField("Department", validators=[DataRequired()])
    semester = SelectField(
        "Semester",
        choices=make_choices([(str(i), f"Semester {i}") for i in range(1, 9)]),
        validators=[DataRequired()],
    )
    email = StringField(
        "College Email",
        validators=[DataRequired(), Email(), Length(max=120)],
    )
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(),
            Length(min=8, max=128, message="Password must be at least 8 characters."),
        ],
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(),
            EqualTo("password", message="Passwords must match."),
        ],
    )
    submit = SubmitField("Create Student Account")

    def validate_email(self, field):
        allowed_domain = current_app.config.get("ALLOWED_EMAIL_DOMAIN", "rvce.edu.in").lower()
        email_val = (field.data or "").strip().lower()
        if not email_val.endswith(f"@{allowed_domain}"):
            raise ValidationError(f"Use your @{allowed_domain} email address.")

    def validate_usn(self, field):
        usn_val = (field.data or "").strip().upper()
        if not re.match(r"^[A-Z0-9]{5,20}$", usn_val):
            raise ValidationError("USN must contain 5-20 alphanumeric characters (e.g., 1RV24CS001).")


class EventForm(FlaskForm):
    title = StringField(
        "Event Title",
        validators=[DataRequired(), Length(min=3, max=160)],
    )
    description = TextAreaField(
        "About Event",
        validators=[DataRequired(), Length(min=10, max=4000)],
    )
    category = SelectField("Category", validators=[DataRequired()])
    club_id = SelectField("Club", coerce=int, validators=[DataRequired()])
    venue = StringField(
        "Venue",
        validators=[DataRequired(), Length(min=2, max=160)],
    )
    lat = FloatField("Latitude", validators=[Optional()], default=12.9237)
    lng = FloatField("Longitude", validators=[Optional()], default=77.4987)
    start_at = DateTimeLocalField(
        "Start Date & Time",
        format="%Y-%m-%dT%H:%M",
        validators=[DataRequired()],
    )
    end_at = DateTimeLocalField(
        "End Date & Time",
        format="%Y-%m-%dT%H:%M",
        validators=[DataRequired()],
    )
    capacity = IntegerField(
        "Capacity",
        validators=[DataRequired(), NumberRange(min=1, max=5000)],
        default=50,
    )
    visibility = SelectField(
        "Visibility",
        choices=make_choices([("public", "Public (Visible to all)"), ("college", "College Only (RVCE)")]),
        validators=[DataRequired()],
    )
    cover = FileField(
        "Cover Image (PNG, JPG, WEBP, max 2 MB)",
        validators=[
            Optional(),
            FileAllowed(["png", "jpg", "jpeg", "webp"], "Only PNG, JPG, JPEG, or WEBP images are allowed."),
        ],
    )
    submit = SubmitField("Save Event")


class ClubForm(FlaskForm):
    name = StringField("Club Name", validators=[DataRequired(), Length(min=2, max=100)])
    color = StringField("Accent Color", validators=[DataRequired(), Length(min=4, max=20)], default="#3B82F6")
    description = TextAreaField("Description", validators=[Optional(), Length(max=1000)])
    submit = SubmitField("Save Club")


class AdminUserCreateForm(FlaskForm):
    name = StringField("Full Name", validators=[DataRequired(), Length(min=2, max=120)])
    usn = StringField("USN / Staff ID", validators=[Optional(), Length(max=20)])
    email = StringField("Email", validators=[DataRequired(), Email(), Length(max=120)])
    role = SelectField(
        "Role",
        choices=make_choices([("student", "Student"), ("organizer", "Organizer"), ("admin", "Admin")]),
        validators=[DataRequired()],
    )
    department = SelectField("Department", validators=[DataRequired()])
    semester = SelectField(
        "Semester",
        choices=make_choices([("", "N/A")] + [(str(i), f"Semester {i}") for i in range(1, 9)]),
        validators=[Optional()],
    )
    password = PasswordField("Initial Password", validators=[DataRequired(), Length(min=8, max=128)])
    submit = SubmitField("Create User")


class AdminResetPasswordForm(FlaskForm):
    new_password = PasswordField(
        "New Password",
        validators=[DataRequired(), Length(min=8, max=128)],
    )
    submit = SubmitField("Reset Password")
