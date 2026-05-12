from datetime import date
from pathlib import Path

from flask import current_app, flash, redirect, render_template, request, send_from_directory, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import func, or_
from sqlalchemy.exc import IntegrityError
from werkzeug.utils import secure_filename

from create_db import Application, CompanyProfile, PlacementDrive, StudentProfile, UserAuth, db
from extensions import bcrypt
from form import (
    AdminSearchForm,
    ApplicationStatusForm,
    CompanyProfileForm,
    LoginForm,
    PlacementDriveForm,
    RegistrationForm,
    StudentProfileForm,
)


def _safe_next_url(url):
    if not url or not isinstance(url, str):
        return None
    url = url.strip()
    if not url.startswith("/") or url.startswith("//"):
        return None
    return url


def _admin_required():
    return current_user.is_authenticated and current_user.role == "admin"


def _company_required():
    return current_user.is_authenticated and current_user.role == "company"


def _student_required():
    return current_user.is_authenticated and current_user.role == "student"


def _active_user_required(user):
    return user is not None and user.is_active_account


def register_all(app):
    @app.route("/")
    def index():
        if current_user.is_authenticated:
            return redirect(url_for("home"))
        return redirect(url_for("login"))

    @app.route("/logout")
    def logout():
        if current_user.is_authenticated:
            flash("Logged out successfully.", "info")
        logout_user()
        return redirect(url_for("login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if current_user.is_authenticated:
            return redirect(url_for("home"))

        form = LoginForm()
        if form.validate_on_submit():
            email = (form.email.data or "").strip().lower()
            user = UserAuth.query.filter_by(email=email).first()
            if not user or not bcrypt.check_password_hash(user.password_hash, form.password.data):
                flash("Invalid email or password.", "danger")
                return render_template("login.html", form=form)
            if not user.is_active_account:
                flash("Your account is deactivated by admin.", "danger")
                return render_template("login.html", form=form)
            if user.role == "company":
                company = user.company
                if company is None or company.approval_status != "approved" or company.is_blacklisted:
                    flash("Company account is not approved/active yet.", "warning")
                    return render_template("login.html", form=form)
            if user.role == "student":
                student = user.student
                if student is not None and student.is_blacklisted:
                    flash("Student account is blacklisted by admin.", "danger")
                    return render_template("login.html", form=form)

            login_user(user, remember=form.remember_me.data)
            next_page = _safe_next_url(request.args.get("next"))
            return redirect(next_page or url_for("home"))

        if request.method == "POST" and form.errors:
            first_error = next(iter(form.errors.values()))[0]
            flash(first_error, "danger")

        return render_template("login.html", form=form)

    @app.route("/register", methods=["GET", "POST"], endpoint="register")
    def signup():
        if current_user.is_authenticated:
            return redirect(url_for("home"))

        form = RegistrationForm()
        if form.validate_on_submit():
            user = UserAuth(
                email=(form.email.data or "").strip().lower(),
                password_hash=bcrypt.generate_password_hash(form.password.data).decode("utf-8"),
                role=form.role.data,
            )
            db.session.add(user)
            try:
                db.session.flush()
            except IntegrityError:
                db.session.rollback()
                flash("Email already exists.", "danger")
                return render_template("register.html", form=form)

            if form.role.data == "student":
                student = StudentProfile(
                    auth_id=user.id,
                    full_name=(form.full_name.data or "").strip(),
                    roll_number=(form.roll_number.data or "").strip(),
                )
                db.session.add(student)
            else:
                company = CompanyProfile(
                    auth_id=user.id,
                    company_name=(form.company_name.data or "").strip(),
                    approval_status="pending",
                )
                db.session.add(company)

            try:
                db.session.commit()
            except IntegrityError:
                db.session.rollback()
                flash("Registration failed due to duplicate data.", "danger")
                return render_template("register.html", form=form)

            flash("Registration successful. Please wait for approval if you are a company.", "success")
            return redirect(url_for("login"))

        return render_template("register.html", form=form)
    
    @app.route("/delete-all", methods=["POST"])
    def delete_all():
        if not _admin_required():
            flash("Admin only action.", "danger")
            return redirect(url_for("home"))
        try:
            num_students = StudentProfile.query.all()
            for x in num_students:
                db.session.delete(x)
            db.session.commit()
        except Exception as e:
            db.session.rollback()
            flash("Failed to delete all data: " + str(e), "danger")
        return redirect(url_for("admin_dashboard"))
    
    @app.route("/home")

    def home():
        user = db.session.get(UserAuth, current_user.id)
        if not _active_user_required(user):
            logout_user()
            flash("Session expired or account deactivated.", "warning")
            return redirect(url_for("login"))

        if user.role == "admin":
            stats = {
                "students": StudentProfile.query.count(),
                "companies": CompanyProfile.query.count(),
                "drives": PlacementDrive.query.count(),
                "applications": Application.query.count(),
            }
            return render_template("home.html", role="admin", stats=stats)

        if user.role == "company":
            company = user.company
            drives = []
            if company:
                drives = PlacementDrive.query.filter_by(company_id=company.id).order_by(PlacementDrive.created_at.desc()).all()
            applicants_per_drive = {d.id: Application.query.filter_by(drive_id=d.id).count() for d in drives}
            return render_template(
                "home.html",
                role="company",
                company=company,
                drives=drives,
                applicants_per_drive=applicants_per_drive,
            )

        student = user.student
        applied = []
        approved_drives = PlacementDrive.query.filter_by(status="approved").order_by(PlacementDrive.application_deadline.asc()).all()
        if student:
            applied = (
                Application.query.filter_by(student_id=student.id)
                .join(PlacementDrive, Application.drive_id == PlacementDrive.id)
                .order_by(Application.application_date.desc())
                .all()
            )
        return render_template(
            "home.html",
            role="student",
            student=student,
            approved_drives=approved_drives,
            applications=applied,
            today=date.today(),
        )

    @app.route("/dashboard")
    @login_required
    def dashboard():
        return redirect(url_for("home"))

    @app.route("/account")
    @login_required
    def account():
        user = db.session.get(UserAuth, current_user.id)
        profile = user.company if user.role == "company" else user.student
        return render_template("account.html", user=user, profile=profile)

    @app.route("/account/edit", methods=["GET", "POST"])
    @login_required
    def account_edit():
        user = db.session.get(UserAuth, current_user.id)
        if user.role == "admin":
            flash("Admin profile is fixed.", "info")
            return redirect(url_for("account"))

        if user.role == "student":
            student = user.student
            form = StudentProfileForm(
                full_name=student.full_name,
                course=student.course or "",
                cgpa=student.cgpa,
                contact=student.contact or "",
            )
            if form.validate_on_submit():
                student.full_name = (form.full_name.data or "").strip()
                student.course = (form.course.data or "").strip() or None
                student.cgpa = form.cgpa.data
                student.contact = (form.contact.data or "").strip() or None
                resume = form.resume.data
                if resume:
                    filename = secure_filename(f"student_{student.id}_{resume.filename}")
                    resume.save(Path(current_app.config["UPLOAD_FOLDER"]) / filename)
                    student.resume_filename = filename
                db.session.commit()
                flash("Profile updated.", "success")
                return redirect(url_for("account"))
            return render_template("account_edit.html", role="student", form=form)

        company = user.company
        form = CompanyProfileForm(
            company_name=company.company_name,
            hr_contact=company.hr_contact or "",
            website=company.website or "",
            about=company.about or "",
        )
        if form.validate_on_submit():
            company.company_name = (form.company_name.data or "").strip()
            company.hr_contact = (form.hr_contact.data or "").strip() or None
            company.website = (form.website.data or "").strip() or None
            company.about = (form.about.data or "").strip() or None
            db.session.commit()
            flash("Profile updated.", "success")
            return redirect(url_for("account"))
        return render_template("account_edit.html", role="company", form=form)

    @app.route("/resume/<filename>")
    @login_required
    def download_resume(filename):
        if not _admin_required() and not _company_required() and not _student_required():
            flash("Access denied.", "danger")
            return redirect(url_for("home"))
        return send_from_directory(current_app.config["UPLOAD_FOLDER"], filename, as_attachment=True)

    @app.route("/admin")
    @login_required
    def admin_dashboard():
        if not _admin_required():
            flash("Admin only page.", "danger")
            return redirect(url_for("home"))

        student_search = (request.args.get("student_q") or "").strip().lower()
        company_search = (request.args.get("company_q") or "").strip().lower()

        students_q = StudentProfile.query
        if student_search:
            students_q = students_q.filter(
                or_(
                    func.lower(StudentProfile.full_name).contains(student_search),
                    func.lower(StudentProfile.roll_number).contains(student_search),
                    func.lower(func.coalesce(StudentProfile.contact, "")).contains(student_search),
                )
            )

        companies_q = CompanyProfile.query
        if company_search:
            companies_q = companies_q.filter(func.lower(CompanyProfile.company_name).contains(company_search))

        stats = {
            "students": StudentProfile.query.count(),
            "companies": CompanyProfile.query.count(),
            "drives": PlacementDrive.query.count(),
            "applications": Application.query.count(),
        }

        return render_template(
            "admin/dashboard.html",
            stats=stats,
            students=students_q.order_by(StudentProfile.id.desc()).all(),
            companies=companies_q.order_by(CompanyProfile.id.desc()).all(),
            drives=PlacementDrive.query.order_by(PlacementDrive.created_at.desc()).all(),
            applications=Application.query.order_by(Application.application_date.desc()).all(),
            student_q=student_search,
            company_q=company_search,
            search_form=AdminSearchForm(),
        )

    @app.route("/admin/company/<int:company_id>/approval", methods=["POST"])
    @login_required
    def admin_company_approval(company_id):
        if not _admin_required():
            return redirect(url_for("home"))
        company = db.session.get(CompanyProfile, company_id)
        if not company:
            flash("Company not found.", "danger")
            return redirect(url_for("admin_dashboard"))
        action = (request.form.get("action") or "").strip().lower()
        if action in {"approve", "reject"}:
            company.approval_status = "approved" if action == "approve" else "rejected"
            db.session.commit()
            flash(f"Company {company.company_name} updated.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/company/<int:company_id>/blacklist", methods=["POST"])
    @login_required
    def admin_company_blacklist(company_id):
        if not _admin_required():
            return redirect(url_for("home"))
        company = db.session.get(CompanyProfile, company_id)
        if not company:
            flash("Company not found.", "danger")
            return redirect(url_for("admin_dashboard"))
        company.is_blacklisted = not company.is_blacklisted
        company.auth.is_active_account = not company.is_blacklisted
        db.session.commit()
        flash("Company blacklist status updated.", "info")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/student/<int:student_id>/blacklist", methods=["POST"])
    @login_required
    def admin_student_blacklist(student_id):
        if not _admin_required():
            return redirect(url_for("home"))
        student = db.session.get(StudentProfile, student_id)
        if not student:
            flash("Student not found.", "danger")
            return redirect(url_for("admin_dashboard"))
        student.is_blacklisted = not student.is_blacklisted
        student.auth.is_active_account = not student.is_blacklisted
        db.session.commit()
        flash("Student blacklist status updated.", "info")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/student/<int:student_id>/delete", methods=["POST"])
    @login_required
    def admin_student_delete(student_id):
        if not _admin_required():
            return redirect(url_for("home"))
        student = db.session.get(StudentProfile, student_id)
        if not student:
            flash("Student not found.", "danger")
            return redirect(url_for("admin_dashboard"))
        db.session.delete(student.auth)
        db.session.commit()
        flash("Student account deleted.", "info")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/company/<int:company_id>/delete", methods=["POST"])
    @login_required
    def admin_company_delete(company_id):
        if not _admin_required():
            return redirect(url_for("home"))
        company = db.session.get(CompanyProfile, company_id)
        if not company:
            flash("Company not found.", "danger")
            return redirect(url_for("admin_dashboard"))
        db.session.delete(company.auth)
        db.session.commit()
        flash("Company account deleted.", "info")
        return redirect(url_for("admin_dashboard"))

    @app.route("/admin/drive/<int:drive_id>/approval", methods=["POST"])
    @login_required
    def admin_drive_approval(drive_id):
        if not _admin_required():
            return redirect(url_for("home"))
        drive = db.session.get(PlacementDrive, drive_id)
        if not drive:
            flash("Drive not found.", "danger")
            return redirect(url_for("admin_dashboard"))
        action = (request.form.get("action") or "").strip().lower()
        if action in {"approve", "reject"}:
            drive.status = "approved" if action == "approve" else "rejected"
            db.session.commit()
            flash("Drive status updated.", "success")
        return redirect(url_for("admin_dashboard"))

    @app.route("/company/drives", methods=["GET", "POST"])
    @login_required
    def company_drives():
        if not _company_required():
            flash("Only companies can access this page.", "danger")
            return redirect(url_for("home"))
        company = current_user.company
        if company is None or company.approval_status != "approved" or company.is_blacklisted:
            flash("Company is not eligible to create drives.", "danger")
            return redirect(url_for("home"))

        form = PlacementDriveForm()
        if form.validate_on_submit():
            drive = PlacementDrive(
                company_id=company.id,
                job_title=(form.job_title.data or "").strip(),
                job_description=(form.job_description.data or "").strip(),
                eligibility_criteria=(form.eligibility_criteria.data or "").strip() or None,
                application_deadline=form.application_deadline.data,
                status="pending",
            )
            db.session.add(drive)
            db.session.commit()
            flash("Drive created and sent for admin approval.", "success")
            return redirect(url_for("company_drives"))

        drives = PlacementDrive.query.filter_by(company_id=company.id).order_by(PlacementDrive.created_at.desc()).all()
        return render_template("company_drives.html", form=form, drives=drives, company=company)

    @app.route("/company/drive/<int:drive_id>/edit", methods=["GET", "POST"])
    @login_required
    def company_edit_drive(drive_id):
        if not _company_required():
            return redirect(url_for("home"))
        drive = db.session.get(PlacementDrive, drive_id)
        if not drive or drive.company.auth_id != current_user.id:
            flash("Drive not found.", "danger")
            return redirect(url_for("company_drives"))

        form = PlacementDriveForm(
            job_title=drive.job_title,
            job_description=drive.job_description,
            eligibility_criteria=drive.eligibility_criteria or "",
            application_deadline=drive.application_deadline,
        )
        if form.validate_on_submit():
            drive.job_title = (form.job_title.data or "").strip()
            drive.job_description = (form.job_description.data or "").strip()
            drive.eligibility_criteria = (form.eligibility_criteria.data or "").strip() or None
            drive.application_deadline = form.application_deadline.data
            if drive.status == "approved":
                drive.status = "pending"
            db.session.commit()
            flash("Drive updated.", "success")
            return redirect(url_for("company_drives"))

        return render_template("drive_edit.html", form=form, drive=drive)

    @app.route("/company/drive/<int:drive_id>/close", methods=["POST"])
    @login_required
    def company_close_drive(drive_id):
        if not _company_required():
            return redirect(url_for("home"))
        drive = db.session.get(PlacementDrive, drive_id)
        if not drive or drive.company.auth_id != current_user.id:
            flash("Drive not found.", "danger")
            return redirect(url_for("company_drives"))
        drive.status = "closed"
        db.session.commit()
        flash("Drive closed.", "info")
        return redirect(url_for("company_drives"))

    @app.route("/company/drive/<int:drive_id>/delete", methods=["POST"])
    @login_required
    def company_delete_drive(drive_id):
        if not _company_required():
            return redirect(url_for("home"))
        drive = db.session.get(PlacementDrive, drive_id)
        if not drive or drive.company.auth_id != current_user.id:
            flash("Drive not found.", "danger")
            return redirect(url_for("company_drives"))
        db.session.delete(drive)
        db.session.commit()
        flash("Drive deleted.", "info")
        return redirect(url_for("company_drives"))

    @app.route("/drive/<int:drive_id>")
    @login_required
    def drive_detail(drive_id):
        drive = db.session.get(PlacementDrive, drive_id)
        if not drive:
            flash("Drive not found.", "danger")
            return redirect(url_for("home"))

        applications = []
        status_forms = {}
        can_manage = _company_required() and drive.company.auth_id == current_user.id
        if can_manage:
            applications = (
                Application.query.filter_by(drive_id=drive.id)
                .join(StudentProfile, Application.student_id == StudentProfile.id)
                .order_by(Application.application_date.desc())
                .all()
            )
            for app_row in applications:
                form = ApplicationStatusForm(prefix=f"app_{app_row.id}")
                form.status.data = app_row.status
                status_forms[app_row.id] = form

        return render_template(
            "drive_detail.html",
            drive=drive,
            can_manage=can_manage,
            applications=applications,
            status_forms=status_forms,
            today=date.today(),
        )

    @app.route("/drive/<int:drive_id>/apply", methods=["POST"])
    @login_required
    def apply_drive(drive_id):
        if not _student_required():
            flash("Only students can apply for drives.", "danger")
            return redirect(url_for("home"))

        student = current_user.student
        drive = db.session.get(PlacementDrive, drive_id)
        if not student or student.is_blacklisted:
            flash("Student account is not active.", "danger")
            return redirect(url_for("home"))
        if not drive or drive.status != "approved" or drive.application_deadline < date.today():
            flash("Drive is not open for applications.", "warning")
            return redirect(url_for("home"))

        app_row = Application(student_id=student.id, drive_id=drive.id, status="applied")
        db.session.add(app_row)
        try:
            db.session.commit()
            flash("Application submitted successfully.", "success")
        except IntegrityError:
            db.session.rollback()
            flash("You have already applied for this drive.", "warning")

        return redirect(url_for("home"))

    @app.route("/application/<int:application_id>/status", methods=["POST"])
    @login_required
    def update_application_status(application_id):
        if not _company_required():
            return redirect(url_for("home"))

        app_row = db.session.get(Application, application_id)
        if not app_row or app_row.drive.company.auth_id != current_user.id:
            flash("Application not found.", "danger")
            return redirect(url_for("home"))

        form = ApplicationStatusForm(prefix=f"app_{app_row.id}")
        if form.validate_on_submit():
            app_row.status = form.status.data
            db.session.commit()
            flash("Application status updated.", "success")

        return redirect(url_for("drive_detail", drive_id=app_row.drive_id))
