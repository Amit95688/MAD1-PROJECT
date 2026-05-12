from datetime import datetime

from flask_login import UserMixin
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()


class UserAuth(db.Model, UserMixin):
    __tablename__ = "user_auth"

    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(120), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    role = db.Column(
        db.Enum("admin", "company", "student", name="user_roles"),
        nullable=False,
    )
    is_active_account = db.Column(db.Boolean, default=True, nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    company = db.relationship(
        "CompanyProfile", backref="auth", uselist=False, cascade="all, delete"
    )
    student = db.relationship(
        "StudentProfile", backref="auth", uselist=False, cascade="all, delete"
    )


class CompanyProfile(db.Model):
    __tablename__ = "company_profile"

    id = db.Column(db.Integer, primary_key=True)
    auth_id = db.Column(db.Integer, db.ForeignKey("user_auth.id"), unique=True, nullable=False)
    company_name = db.Column(db.String(150), nullable=False, index=True)
    hr_contact = db.Column(db.String(20))
    website = db.Column(db.String(255))
    about = db.Column(db.Text)
    approval_status = db.Column(
        db.Enum("pending", "approved", "rejected", name="company_approval"),
        default="pending",
        nullable=False,
    )
    is_blacklisted = db.Column(db.Boolean, default=False, nullable=False)

    drives = db.relationship(
        "PlacementDrive", backref="company", cascade="all, delete-orphan"
    )


class StudentProfile(db.Model):
    __tablename__ = "student_profile"

    id = db.Column(db.Integer, primary_key=True)
    auth_id = db.Column(db.Integer, db.ForeignKey("user_auth.id"), unique=True, nullable=False)
    full_name = db.Column(db.String(120), nullable=False, index=True)
    roll_number = db.Column(db.String(50), unique=True, nullable=False, index=True)
    course = db.Column(db.String(100))
    cgpa = db.Column(db.Float)
    contact = db.Column(db.String(20), index=True)
    resume_filename = db.Column(db.String(255))
    is_blacklisted = db.Column(db.Boolean, default=False, nullable=False)

    applications = db.relationship(
        "Application", backref="student", cascade="all, delete-orphan"
    )


class PlacementDrive(db.Model):
    __tablename__ = "placement_drive"

    id = db.Column(db.Integer, primary_key=True)
    company_id = db.Column(db.Integer, db.ForeignKey("company_profile.id"), nullable=False)
    job_title = db.Column(db.String(150), nullable=False)
    job_description = db.Column(db.Text, nullable=False)
    eligibility_criteria = db.Column(db.Text)
    application_deadline = db.Column(db.Date, nullable=False)
    status = db.Column(
        db.Enum("pending", "approved", "closed", "rejected", name="drive_status"),
        default="pending",
        nullable=False,
    )
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    applications = db.relationship(
        "Application", backref="drive", cascade="all, delete-orphan"
    )


class Application(db.Model):
    __tablename__ = "application"

    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.Integer, db.ForeignKey("student_profile.id"), nullable=False)
    drive_id = db.Column(db.Integer, db.ForeignKey("placement_drive.id"), nullable=False)
    application_date = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    status = db.Column(
        db.Enum("applied", "shortlisted", "selected", "rejected", name="application_status"),
        default="applied",
        nullable=False,
    )

    __table_args__ = (
        db.UniqueConstraint("student_id", "drive_id", name="uq_student_drive_application"),
    )

