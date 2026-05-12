from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField
from wtforms import BooleanField, FloatField, PasswordField, SelectField, StringField, SubmitField, TextAreaField
from wtforms.fields import DateField
from wtforms.validators import DataRequired, Email, EqualTo, Length, NumberRange, Optional, ValidationError

from create_db import StudentProfile, UserAuth


class RegistrationForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email(check_deliverability=False)])
    password = PasswordField("Password", validators=[DataRequired(), Length(min=6, max=128)])
    confirm_password = PasswordField("Confirm Password", validators=[DataRequired(), EqualTo("password")])
    role = SelectField("Role", choices=[("student", "Student"), ("company", "Company")], default="student")

    full_name = StringField("Full Name", validators=[Optional(), Length(max=120)])
    roll_number = StringField("Roll Number", validators=[Optional(), Length(max=50)])
    company_name = StringField("Company Name", validators=[Optional(), Length(max=150)])

    submit = SubmitField("Register")

    def validate_email(self, field):
        em = (field.data or "").strip().lower()
        if UserAuth.query.filter_by(email=em).first():
            raise ValidationError("Email is already registered.")
        field.data = em

    def validate_roll_number(self, field):
        roll = (field.data or "").strip()
        if self.role.data == "student":
            if not roll:
                raise ValidationError("Roll number is required for student registration.")
            existing = StudentProfile.query.filter_by(roll_number=roll).first()
            if existing:
                raise ValidationError("This roll number is already registered.")
        field.data = roll

    def validate_full_name(self, field):
        value = (field.data or "").strip()
        if self.role.data == "student" and not value:
            raise ValidationError("Full name is required for student registration.")
        field.data = value

    def validate_company_name(self, field):
        value = (field.data or "").strip()
        if self.role.data == "company" and not value:
            raise ValidationError("Company name is required for company registration.")
        field.data = value


class LoginForm(FlaskForm):
    email = StringField("Email", validators=[DataRequired(), Email(check_deliverability=False)])
    password = PasswordField("Password", validators=[DataRequired()])
    remember_me = BooleanField("Remember Me")
    submit = SubmitField("Login")


class StudentProfileForm(FlaskForm):
    full_name = StringField("Full Name", validators=[DataRequired(), Length(max=120)])
    course = StringField("Course", validators=[Optional(), Length(max=100)])
    cgpa = FloatField("CGPA", validators=[Optional(), NumberRange(min=0, max=10)])
    contact = StringField("Contact", validators=[Optional(), Length(max=20)])
    resume = FileField("Resume (PDF)", validators=[Optional(), FileAllowed(["pdf"], "Only PDF resumes are allowed.")])
    submit = SubmitField("Save Profile")


class CompanyProfileForm(FlaskForm):
    company_name = StringField("Company Name", validators=[DataRequired(), Length(max=150)])
    hr_contact = StringField("HR Contact", validators=[Optional(), Length(max=20)])
    website = StringField("Website", validators=[Optional(), Length(max=255)])
    about = TextAreaField("About", validators=[Optional(), Length(max=3000)])
    submit = SubmitField("Save Profile")


class PlacementDriveForm(FlaskForm):
    job_title = StringField("Job Title", validators=[DataRequired(), Length(max=150)])
    job_description = TextAreaField("Job Description", validators=[DataRequired(), Length(max=4000)])
    eligibility_criteria = TextAreaField("Eligibility Criteria", validators=[Optional(), Length(max=2000)])
    application_deadline = DateField("Application Deadline", validators=[DataRequired()])
    submit = SubmitField("Save Drive")


class ApplicationStatusForm(FlaskForm):
    status = SelectField(
        "Status",
        choices=[("applied", "Applied"), ("shortlisted", "Shortlisted"), ("selected", "Selected"), ("rejected", "Rejected")],
        validators=[DataRequired()],
    )
    submit = SubmitField("Update")


class AdminSearchForm(FlaskForm):
    q = StringField("Search", validators=[Optional(), Length(max=120)])
    submit = SubmitField("Search")