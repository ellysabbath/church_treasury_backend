from django.urls import path
from django.conf import settings
from django.conf.urls.static import static
from rest_framework_simplejwt.views import TokenRefreshView

# Auth
from accounts import views as auth

# Churches
from churches import views as churches

# Treasury
from treasury import views as treasury

# Reports
from reports import views as reports

urlpatterns = [
    # ============================================================
    # AUTH
    # ============================================================
    path("api/auth/login/", auth.login_view, name="login"),
    path("api/auth/refresh/", TokenRefreshView.as_view(), name="refresh"),
    path("api/auth/me/", auth.me_view, name="me"),
    path("api/auth/logout/", auth.logout_view, name="logout"),

    # Register + OTP
    path("api/auth/register/request-otp/", auth.register_request_otp, name="register-otp"),
    path("api/auth/register/verify-otp/", auth.register_verify_otp, name="register-verify"),

    # Reset password + OTP
    path("api/auth/reset/request-otp/", auth.request_reset_otp, name="reset-otp"),
    path("api/auth/reset/verify-otp/", auth.request_reset_otp, name="reset-verify"),
    path("api/auth/reset/confirm/", auth.reset_password, name="reset-confirm"),
    path("api/users/", auth.users_list, name="users-list"),

    # SMS
    path("api/auth/test-sms/", auth.test_sms, name="test-sms"),
    path("api/auth/sms-logs/", auth.sms_logs, name="sms-logs"),

    # Profile
    path("api/auth/profile/", auth.update_profile, name="update-profile"),
    path("api/auth/change-password/", auth.change_password, name="change-password"),

    # ============================================================
    # MTAA
    # ============================================================
    path("api/mtaa/", churches.MtaaListCreate.as_view()),
    path("api/mtaa/<uuid:pk>/", churches.MtaaDetail.as_view()),

    # ============================================================
    # CHURCHES
    # ============================================================
    path("api/churches/", churches.ChurchListCreate.as_view()),
    path("api/churches/<uuid:pk>/", churches.ChurchDetail.as_view()),

    # ============================================================
    # SETTINGS
    # ============================================================
    path("api/settings/", churches.SettingsListCreate.as_view()),
    path("api/settings/<uuid:pk>/", churches.SettingsDetail.as_view()),

    # ============================================================
    # DEPARTMENTS (21 — read-only)
    # ============================================================
    path("api/departments/", treasury.DepartmentList.as_view()),
    path("api/departments/<str:pk>/", treasury.DepartmentDetail.as_view()),

    # ============================================================
    # SABBATH ENTRIES
    # ============================================================
    path("api/entries/", treasury.EntryListCreate.as_view()),
    path("api/entries/<uuid:pk>/", treasury.EntryDetail.as_view()),
    path("api/entries/<uuid:pk>/approve/", treasury.EntryApprove.as_view()),
    path("api/entries/<uuid:pk>/reject/", treasury.EntryReject.as_view()),

    # ============================================================
    # EXPENSES
    # ============================================================
    path("api/expenses/", treasury.ExpenseListCreate.as_view()),
    path("api/expenses/<uuid:pk>/", treasury.ExpenseDetail.as_view()),

    # ============================================================
    # REQUISITIONS
    # ============================================================
    path("api/requisitions/", treasury.RequisitionListCreate.as_view()),
    path("api/requisitions/<uuid:pk>/", treasury.RequisitionDetail.as_view()),
    path("api/requisitions/<uuid:pk>/approve/", treasury.RequisitionApprove.as_view()),
    path("api/requisitions/<uuid:pk>/reject/", treasury.RequisitionReject.as_view()),
    path("api/requisitions/<uuid:pk>/pay/", treasury.RequisitionPay.as_view()),

    # ============================================================
    # BUDGETS
    # ============================================================
    path("api/budgets/", treasury.BudgetListCreate.as_view()),
    path("api/budgets/<uuid:pk>/", treasury.BudgetDetail.as_view()),
    path("api/budgets/<uuid:pk>/approve/", treasury.BudgetApprove.as_view()),

    # ============================================================
    # BUDGET TRANSFERS
    # ============================================================
    path("api/transfers/", treasury.TransferListCreate.as_view()),
    path("api/transfers/<uuid:pk>/", treasury.TransferDetail.as_view()),

    # ============================================================
    # AUDIT
    # ============================================================
    path("api/audit/", treasury.AuditList.as_view()),

    # ============================================================
    # REPORTS — SEC + Financial Statement
    # ============================================================
    path("api/reports/<uuid:church_id>/<str:month>/sec/generate/", reports.generate_sec),
    path("api/reports/<uuid:church_id>/<str:month>/statement/generate/", reports.generate_statement),
    path("api/reports/", reports.ReportList.as_view()),
    path("api/reports/<uuid:pk>/", reports.ReportDetail.as_view()),
    path("api/reports/<uuid:pk>/pdf/", reports.download_pdf),
    path("api/reports/<uuid:pk>/excel/", reports.download_excel),
    path("api/reports/<uuid:pk>/submit/", reports.submit_report),
    # Users
   path("api/users/", auth.users_list, name="users-list"),
   path("api/users/<uuid:pk>/", auth.user_detail, name="user-detail"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)