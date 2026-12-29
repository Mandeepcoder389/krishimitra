from flask_wtf import FlaskForm
from wtforms import BooleanField, PasswordField, SelectField, StringField
from wtforms.validators import DataRequired, Email, EqualTo, Length, Optional, Regexp


LANG_CHOICES = [("en", "English"), ("bn", "বাংলা (Bengali)"), ("hi", "हिन्दी (Hindi)")]


class LoginForm(FlaskForm):
    identifier = StringField(
        "Email Address",
        validators=[DataRequired(message="Enter your email address."), Length(max=160)],
    )
    password = PasswordField("Password", validators=[DataRequired(message="Enter your password.")])
    remember_me = BooleanField("Keep me signed in")


class RegisterForm(FlaskForm):
    full_name = StringField(
        "Full Name",
        validators=[DataRequired(message="Full name is required."), Length(min=2, max=120)],
    )
    email = StringField(
        "Email Address",
        validators=[DataRequired(message="Email address is required."), Email(message="Enter a valid email address."), Length(max=160)],
    )
    mobile = StringField(
        "Mobile Number",
        validators=[
            Optional(),
            Regexp(r"^\+?[0-9\s-]{10,15}$", message="Enter a valid 10–15 digit mobile number."),
        ],
    )
    state = StringField("State", validators=[Optional(), Length(max=80)])
    district = StringField("District", validators=[Optional(), Length(max=80)])
    preferred_language = SelectField("Preferred Language", choices=LANG_CHOICES, default="en")
    password = PasswordField(
        "Password",
        validators=[
            DataRequired(message="Password is required."),
            Length(min=8, max=128, message="Password must be at least 8 characters long."),
        ],
    )
    confirm_password = PasswordField(
        "Confirm Password",
        validators=[
            DataRequired(message="Please confirm your password."),
            EqualTo("password", message="Passwords must match."),
        ],
    )


class ForgotPasswordForm(FlaskForm):
    email = StringField(
        "Registered Email Address",
        validators=[DataRequired(message="Enter your email address."), Email(message="Enter a valid email address.")],
    )


class ResetPasswordForm(FlaskForm):
    password = PasswordField(
        "New Password",
        validators=[DataRequired(), Length(min=8, max=128, message="Password must be at least 8 characters.")],
    )
    confirm_password = PasswordField(
        "Confirm New Password",
        validators=[DataRequired(), EqualTo("password", message="Passwords must match.")],
    )


class VerifyOTPForm(FlaskForm):
    otp_code = StringField(
        "6-Digit Verification Code",
        validators=[
            DataRequired(message="Enter the 6-digit code sent to your email."),
            Regexp(r"^\d{6}$", message="Please enter a valid 6-digit numeric code."),
        ],
    )


class ProfileForm(FlaskForm):
    full_name = StringField("Full Name", validators=[DataRequired(), Length(min=2, max=120)])
    mobile = StringField(
        "Mobile Number",
        validators=[Optional(), Regexp(r"^\+?[0-9\s-]{10,15}$", message="Enter a valid mobile number.")],
    )
    state = StringField("State", validators=[Optional(), Length(max=80)])
    district = StringField("District", validators=[Optional(), Length(max=80)])
    village = StringField("Village / Town", validators=[Optional(), Length(max=120)])
    preferred_language = SelectField("Preferred Language", choices=LANG_CHOICES, default="en")
    theme_preference = SelectField(
        "Interface Theme",
        choices=[("light", "Light (Cream & Forest)"), ("dark", "Dark (Night Soil)")],
        default="light",
    )


class ChangePasswordForm(FlaskForm):
    current_password = PasswordField("Current Password", validators=[DataRequired()])
    new_password = PasswordField(
        "New Password",
        validators=[DataRequired(), Length(min=8, max=128, message="Use at least 8 characters.")],
    )
    confirm_password = PasswordField(
        "Confirm New Password",
        validators=[DataRequired(), EqualTo("new_password", message="Passwords must match.")],
    )
