from django.contrib import admin
from .models import Tienda, Rol, Usuario, Cliente, Producto, SesionCaja, Venta, VentaDetalle

@admin.register(Tienda)
class TiendaAdmin(admin.ModelAdmin):
    list_display = ('nombre_tienda', 'propietario_nombre', 'telefono', 'estado_suscripcion', 'fecha_corte')
    list_filter = ('estado_suscripcion',)
    search_fields = ('nombre_tienda', 'propietario_nombre')

@admin.register(Rol)
class RolAdmin(admin.ModelAdmin):
    list_display = ('id', 'nombre')

@admin.register(Usuario)
class UsuarioAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'email', 'tienda', 'rol', 'activo')
    list_filter = ('activo', 'rol', 'tienda')
    search_fields = ('nombre', 'email')

@admin.register(Cliente)
class ClienteAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'cedula_o_nit', 'telefono', 'direccion', 'created_at')
    search_fields = ('nombre', 'cedula_o_nit', 'telefono')

@admin.register(Producto)
class ProductoAdmin(admin.ModelAdmin):
    list_display = ('nombre', 'codigo_barras', 'tienda', 'precio_venta', 'stock_actual', 'stock_minimo')
    list_filter = ('tienda',)
    search_fields = ('nombre', 'codigo_barras')

@admin.register(SesionCaja)
class SesionCajaAdmin(admin.ModelAdmin):
    list_display = ('id', 'tienda', 'usuario', 'estado', 'monto_inicial', 'fecha_apertura', 'fecha_cierre')
    list_filter = ('estado', 'tienda')

class VentaDetalleInline(admin.TabularInline):
    model = VentaDetalle
    extra = 1

@admin.register(Venta)
class VentaAdmin(admin.ModelAdmin):
    list_display = ('id', 'tienda', 'usuario', 'cliente', 'total', 'efectivo_recibido', 'cambio_devuelto', 'fecha_hora')
    list_filter = ('tienda', 'fecha_hora')
    inlines = [VentaDetalleInline]