from django.urls import include, path
from rest_framework.routers import DefaultRouter

from . import views

router = DefaultRouter()
router.register(r'menu', views.MenuItemViewSet, basename='restaurant-menu')
router.register(r'bookings', views.TableBookingViewSet, basename='restaurant-bookings')
router.register(r'orders', views.RestaurantOrderViewSet, basename='restaurant-orders')

urlpatterns = [
    path('profile/me/', views.profile_me, name='restaurant-profile-me'),
    path('dashboard/', views.dashboard, name='restaurant-dashboard'),
    path('public/venues/', views.public_venues, name='restaurant-public-list'),
    path('public/venues/<uuid:venue_id>/', views.public_venue_detail, name='restaurant-public-detail'),
    path('public/venues/<uuid:venue_id>/book/', views.public_book, name='restaurant-public-book'),
    path('public/venues/<uuid:venue_id>/orders/', views.public_create_order, name='restaurant-public-order-create'),
    path('public/orders/<uuid:order_id>/pay/', views.public_pay_order, name='restaurant-public-order-pay'),
    path('public/orders/<uuid:order_id>/confirm-payment/', views.public_confirm_order_payment, name='restaurant-public-order-confirm'),
    path('', include(router.urls)),
]
