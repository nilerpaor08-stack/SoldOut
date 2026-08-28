from django.db import models
from datetime import timedelta
from django.utils import timezone

class Tienda(models.Model):
    nombre_tienda = models.CharField(max_length=100)
    propietario_nombre = models.CharField(max_length=100)
    telefono = models.CharField(max_length=20, blank=True, null=True)
    direccion = models.CharField(max_length=255, blank=True, null=True)
    estado_suscripcion = models.CharField(max_length=30, default='activo')
    fecha_corte = models.DateTimeField(default=timezone.now) # Manejo de fecha y hora exacta
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.nombre_tienda

    class Meta:
        db_table = 'tiendas'


class Rol(models.Model):
    nombre = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return self.nombre

    class Meta:
        db_table = 'roles'


class Usuario(models.Model):
    tienda = models.ForeignKey(Tienda, on_delete=models.CASCADE)
    rol = models.ForeignKey(Rol, on_delete=models.CASCADE)
    nombre = models.CharField(max_length=100)
    email = models.EmailField(max_length=100, unique=True)
    password_hash = models.CharField(max_length=255)
    activo = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.nombre} ({self.email})"

    class Meta:
        db_table = 'usuarios'


class Cliente(models.Model):
    tienda = models.ForeignKey(Tienda, on_delete=models.CASCADE)
    nombre = models.CharField(max_length=150)
    cedula_o_nit = models.CharField(max_length=50, blank=True, null=True)
    telefono = models.CharField(max_length=20, blank=True, null=True)
    direccion = models.CharField(max_length=255, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.nombre} ({self.cedula_o_nit or 'Sin documento'})"

    class Meta:
        db_table = 'clientes'


class Producto(models.Model):
    tienda = models.ForeignKey(Tienda, on_delete=models.CASCADE)
    codigo_barras = models.CharField(max_length=100)
    nombre = models.CharField(max_length=150)
    precio_venta = models.DecimalField(max_digits=10, decimal_places=2)
    stock_actual = models.IntegerField(default=0)
    stock_minimo = models.IntegerField(default=5)

    def __str__(self):
        return f"{self.nombre} - ${self.precio_venta}"

    class Meta:
        db_table = 'productos'
        constraints = [
            models.UniqueConstraint(fields=['tienda', 'codigo_barras'], name='unq_tienda_codigo')
        ]


class SesionCaja(models.Model):
    tienda = models.ForeignKey(Tienda, on_delete=models.CASCADE)
    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE)
    monto_inicial = models.DecimalField(max_digits=10, decimal_places=2)
    total_ventas_efectivo = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    monto_final_real = models.DecimalField(max_digits=10, decimal_places=2, default=0.00)
    estado = models.CharField(max_length=20, default='ABIERTA')
    fecha_apertura = models.DateTimeField(auto_now_add=True)
    fecha_cierre = models.DateTimeField(blank=True, null=True)

    def __str__(self):
        return f"Caja #{self.id} - Estado: {self.estado}"

    class Meta:
        db_table='sesiones_caja'


class Venta(models.Model):
    tienda = models.ForeignKey(Tienda, on_delete=models.CASCADE)
    sesion_caja = models.ForeignKey(SesionCaja, on_delete=models.CASCADE)
    usuario = models.ForeignKey(Usuario, on_delete=models.CASCADE)
    cliente = models.ForeignKey(Cliente, on_delete=models.SET_NULL, null=True, blank=True)
    total = models.DecimalField(max_digits=10, decimal_places=2)
    efectivo_recibido = models.DecimalField(max_digits=10, decimal_places=2)
    cambio_devuelto = models.DecimalField(max_digits=10, decimal_places=2)
    fecha_hora = models.DateTimeField(auto_now_add=True)
    metodo_pago = models.CharField(max_length=50, default='Efectivo')

    def __str__(self):
        return f"Venta #{self.id} - Total: ${self.total}"

    class Meta:
        db_table = 'ventas'


class VentaDetalle(models.Model):
    venta = models.ForeignKey(Venta, related_name='detalles', on_delete=models.CASCADE)
    producto = models.ForeignKey(Producto, on_delete=models.CASCADE)
    cantidad = models.IntegerField()
    precio_unitario = models.DecimalField(max_digits=10, decimal_places=2)

    def __str__(self):
        return f"{self.cantidad}x {self.producto.nombre}"

    class Meta:
        db_table = 'ventas_detalle'


class ConfiguracionCaja(models.Model):
    tienda = models.OneToOneField(Tienda, on_delete=models.CASCADE)
    hora_apertura = models.TimeField(default='08:00:00')
    hora_cierre = models.TimeField(default='18:00:00')