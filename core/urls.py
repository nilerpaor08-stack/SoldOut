from django.urls import path
from . import views

urlpatterns = [
    path('login/', views.login_view, name='login'),
    path('registro/', views.registro_view, name='registro'),
    path('logout/', views.logout_view, name='logout'),
    path('', views.home, name='home'),
    path('ventas/', views.pos_view, name='pos'),
    path('ventas/buscar/', views.buscar_producto_codigo, name='buscar_producto'),
    path('ventas/detalle/<int:venta_id>/', views.detalle_factura_json, name='detalle_factura_json'),
    
    # --- Rutas CRUD Clientes ---
    path('clientes/', views.lista_clientes, name='lista_clientes'),
    path('clientes/crear/', views.crear_cliente, name='crear_cliente'),
    path('clientes/editar/<int:pk>/', views.editar_cliente, name='editar_cliente'),
    path('clientes/eliminar/<int:pk>/', views.eliminar_cliente, name='eliminar_cliente'),
    path('ventas/buscar-cliente/', views.buscar_cliente_nombre, name='buscar_cliente_nombre'),

    # --- Rutas CRUD Inventario ---
    path('inventario/', views.lista_inventario, name='inventario'),
    path('inventario/crear/', views.crear_producto, name='crear_producto'),
    path('inventario/editar/<int:pk>/', views.editar_producto, name='editar_producto'),
    path('inventario/eliminar/<int:pk>/', views.eliminar_producto, name='eliminar_producto'),
]