from django.urls import path

from . import postpaid_checkout, standard, views

app_name = "billing"
urlpatterns = [
    path("standard/", standard.checkout_page, name="standard"),
    path("start/", views.after_login, name="after_login"),
    path("pro/", views.pro_preview, name="pro_preview"),
    path("pro/trial/", views.trial_action, name="trial_action"),
    path("choose/", views.choose, name="choose"),
    path("select/", views.save_selection, name="select"),
    path("review/", views.review, name="review"),
    path("", views.overview, name="overview"),
    path("checkout/", views.checkout, name="checkout"),
    path("cancel/", views.cancellation_review, name="cancellation_review"),
    path("cancel/confirm/", views.cancel, name="cancel"),
    path(
        "bills/<uuid:bill_id>/pay/",
        postpaid_checkout.checkout_page,
        name="postpaid_pay",
    ),
    path(
        "bills/<uuid:bill_id>/order/",
        postpaid_checkout.create_order,
        name="postpaid_create",
    ),
    path(
        "bills/<uuid:bill_id>/verify/",
        postpaid_checkout.verify_payment,
        name="postpaid_verify",
    ),
    path(
        "webhooks/razorpay/postpaid/",
        postpaid_checkout.webhook,
        name="postpaid_webhook",
    ),
    path("webhooks/razorpay/", views.webhook, name="webhook"),
]
