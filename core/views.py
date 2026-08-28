from django.shortcuts import render, get_object_or_404, redirect
from django.http import JsonResponse
from django.utils import timezone
from django.db.models import Sum
from decimal import Decimal
from datetime import timedelta
from .models import Producto, Cliente, Venta, VentaDetalle, SesionCaja, Tienda, Usuario, ConfiguracionCaja, Rol
import json
from django.contrib.auth import logout
from django.contrib.auth.hashers import make_password, check_password

# --- FUNCIÓN AUXILIAR MULTITENANT ---
def obtener_tienda_usuario(request):
    """Obtiene la tienda asociada al usuario logueado en la sesión actual."""
    tienda_id = request.session.get('tienda_id')
    if tienda_id:
        return Tienda.objects.filter(id=tienda_id).first()
    return None  # Retorna None para forzar que el sistema detecte que no hay tienda y pida iniciar sesión

def registro_view(request):
    if request.method == 'POST':
        nombre_tienda = request.POST.get('nombre_tienda')
        propietario = request.POST.get('propietario')
        email = request.POST.get('email')
        password = request.POST.get('password')

        if not propietario:
            return render(request, 'registro.html', {'error': 'El nombre del propietario o responsable es obligatorio.'})

        if Usuario.objects.filter(email=email).exists():
            return render(request, 'registro.html', {'error': 'El correo ya está registrado.'})

        rol_cajero, created = Rol.objects.get_or_create(nombre='Cajero')

        # Asignación de 30 días de suscripción al registrarse
        fecha_30_dias = timezone.now() + timedelta(days=30)

        tienda = Tienda.objects.create(
            nombre_tienda=nombre_tienda,
            propietario_nombre=propietario,
            fecha_corte=fecha_30_dias
        )

        password_cifrada = make_password(password) if password else ''

        Usuario.objects.create(
            tienda=tienda,
            rol=rol_cajero,
            nombre=propietario,
            email=email,
            password_hash=password_cifrada,
            activo=True
        )

        return redirect('login')
        
    return render(request, 'registro.html')

def login_view(request):
    if request.method == 'POST':
        nombre_usuario = request.POST.get('nombre')
        password = request.POST.get('password')
        
        try:
            usuario = Usuario.objects.get(nombre=nombre_usuario)
            
            if not check_password(password, usuario.password_hash):
                return render(request, 'login.html', {'error': 'Contraseña incorrecta.'})
            
            # --- VALIDACIÓN DE SUSCRIPCIÓN (30 DÍAS) ---
            tienda = usuario.tienda
            ahora = timezone.now()
            
            if tienda.fecha_corte and tienda.fecha_corte < ahora:
                return render(request, 'login.html', {
                    'error': 'Tu suscripción ha expirado. Para que vuelva a funcionar, realiza el pago de $100,000 COP a nuestro Nequi: 3242329685.'
                })
            
            request.session['usuario_id'] = usuario.id
            request.session['usuario_nombre'] = usuario.nombre
            request.session['tienda_id'] = tienda.id
            request.session['tienda_nombre'] = tienda.nombre_tienda

            return redirect('home')
                
        except Usuario.DoesNotExist:
            return render(request, 'login.html', {'error': 'El usuario no existe.'})
        except Exception as e:
            return render(request, 'login.html', {'error': f'Ocurrió un error: {str(e)}'})
            
    return render(request, 'login.html')

def home(request):
    tienda = obtener_tienda_usuario(request)
    if not tienda:
        return redirect('login')
        
    now = timezone.now()
    
    # --- VERIFICAR SI FALTAN 3 DÍAS O MENOS PARA EL VENCIMIENTO ---
    alerta_vencimiento = None
    if tienda.fecha_corte:
        dias_restantes = (tienda.fecha_corte - now).days
        if dias_restantes < 0:
            return redirect('logout') # Si expira estando dentro, cierra sesión
        elif 0 <= dias_restantes <= 3:
            alerta_vencimiento = f"⚠️ ¡Atención! Tu suscripción vence en {dias_restantes} día(s). Recuerda realizar tu pago de $100,000 a Nequi: 3242329685 para evitar la suspensión."

    config_caja, created = ConfiguracionCaja.objects.get_or_create(
        tienda=tienda,
        defaults={'hora_apertura': '08:00:00', 'hora_cierre': '18:00:00'}
    )

    ventas_mes = Venta.objects.filter(
        tienda=tienda,
        fecha_hora__month=now.month,
        fecha_hora__year=now.year
    ).aggregate(Sum('total'))['total__sum'] or Decimal('0.00')

    detalles_mes = VentaDetalle.objects.filter(
        venta__tienda=tienda,
        venta__fecha_hora__month=now.month,
        venta__fecha_hora__year=now.year
    )
    ganancias_mes = sum((d.cantidad * d.precio_unitario) for d in detalles_mes)

    total_inventario = Producto.objects.filter(tienda=tienda).aggregate(Sum('stock_actual'))['stock_actual__sum'] or 0
    facturas = Venta.objects.filter(tienda=tienda).order_by('-fecha_hora')[:10]
    sesion_caja_activa = SesionCaja.objects.filter(tienda=tienda, estado='ABIERTA').first()

    if request.method == 'POST':
        if 'actualizar_horarios' in request.POST:
            config_caja.hora_apertura = request.POST.get('hora_apertura')
            config_caja.hora_cierre = request.POST.get('hora_cierre')
            config_caja.save()
            return redirect('home')

        if 'toggle_caja' in request.POST:
            if sesion_caja_activa:
                sesion_caja_activa.estado = 'CERRADA'
                sesion_caja_activa.fecha_cierre = timezone.now()
                sesion_caja_activa.save()
            else:
                hora_actual = timezone.localtime().time()
                if hora_actual < config_caja.hora_apertura or hora_actual > config_caja.hora_cierre:
                    return redirect('home')

                usuario_id = request.session.get('usuario_id')
                usuario = Usuario.objects.filter(id=usuario_id).first() or Usuario.objects.filter(tienda=tienda).first()
                if usuario:
                    SesionCaja.objects.create(
                        tienda=tienda,
                        usuario=usuario,
                        monto_inicial=Decimal('0.00'),
                        estado='ABIERTA'
                    )
            return redirect('home')

    context = {
        'ventas_mes': ventas_mes,
        'ganancias_mes': ganancias_mes,
        'total_inventario': total_inventario,
        'facturas': facturas,
        'caja_abierta': bool(sesion_caja_activa),
        'sesion_caja': sesion_caja_activa,
        'config_caja': config_caja,
        'alerta_vencimiento': alerta_vencimiento,
    }
    return render(request, 'home.html', context)


# --- CRUD DE CLIENTES (Aislado por Tienda) ---
def lista_clientes(request):
    tienda = obtener_tienda_usuario(request)
    clientes = Cliente.objects.filter(tienda=tienda)
    return render(request, 'clientes.html', {'clientes': clientes})

def crear_cliente(request):
    tienda = obtener_tienda_usuario(request)
    if request.method == 'POST':
        Cliente.objects.create(
            tienda=tienda,
            nombre=request.POST.get('nombre'),
            cedula_o_nit=request.POST.get('cedula_o_nit'),
            telefono=request.POST.get('telefono'),
            direccion=request.POST.get('direccion')
        )
    return redirect('lista_clientes')

def editar_cliente(request, pk):
    tienda = obtener_tienda_usuario(request)
    cliente = get_object_or_404(Cliente, pk=pk, tienda=tienda)
    if request.method == 'POST':
        cliente.nombre = request.POST.get('nombre')
        cliente.cedula_o_nit = request.POST.get('cedula_o_nit')
        cliente.telefono = request.POST.get('telefono')
        cliente.direccion = request.POST.get('direccion')
        cliente.save()
    return redirect('lista_clientes')

def eliminar_cliente(request, pk):
    tienda = obtener_tienda_usuario(request)
    cliente = get_object_or_404(Cliente, pk=pk, tienda=tienda)
    if request.method == 'POST':
        cliente.delete()
    return redirect('lista_clientes')

def buscar_cliente_nombre(request):
    query = request.GET.get('q', '')
    tienda = obtener_tienda_usuario(request)
    clientes = Cliente.objects.filter(tienda=tienda, nombre__icontains=query)[:10]
    
    resultados = []
    for c in clientes:
        resultados.append({
            'id': c.id,
            'nombre': c.nombre,
            'cedula_o_nit': c.cedula_o_nit or 'N/A'
        })
    return JsonResponse({'success': True, 'clientes': resultados})


# --- POS (Aislado por Tienda) ---
def pos_view(request):
    tienda = obtener_tienda_usuario(request)
    productos = Producto.objects.filter(tienda=tienda)
    clientes = Cliente.objects.filter(tienda=tienda)
    
    if request.method == 'POST':
        try:
            data = json.loads(request.body)
            cliente_id = data.get('cliente_id')
            cart = data.get('cart', [])
            metodo_pago = data.get('metodo_pago', 'Efectivo') 
            efectivo_recibido = float(data.get('efectivo_recibido', 0))

            if not cart:
                return JsonResponse({'success': False, 'error': 'El carrito está vacío'})

            total_venta = sum(item['precio'] * item['cantidad'] for item in cart)
            
            if metodo_pago != 'Efectivo':
                efectivo_recibido = total_venta

            if efectivo_recibido < total_venta:
                return JsonResponse({'success': False, 'error': 'El efectivo recibido es menor al total'})

            cambio = efectivo_recibido - total_venta

            usuario_id = request.session.get('usuario_id')
            usuario = Usuario.objects.filter(id=usuario_id).first() or Usuario.objects.filter(tienda=tienda).first()
            sesion_caja = SesionCaja.objects.filter(tienda=tienda, estado='ABIERTA').first()
            cliente = Cliente.objects.filter(id=cliente_id, tienda=tienda).first() if cliente_id else None

            if not sesion_caja:
                return JsonResponse({'success': False, 'error': 'No hay una sesión de caja abierta'})

            venta = Venta.objects.create(
                tienda=tienda,
                sesion_caja=sesion_caja,
                usuario=usuario,
                cliente=cliente,
                total=total_venta,
                efectivo_recibido=efectivo_recibido,
                cambio_devuelto=cambio
            )

            detalles_recibo = []
            for item in cart:
                producto = Producto.objects.get(id=item['id'], tienda=tienda)
                cantidad = item['cantidad']
                
                VentaDetalle.objects.create(
                    venta=venta,
                    producto=producto,
                    cantidad=cantidad,
                    precio_unitario=producto.precio_venta
                )

                producto.stock_actual -= cantidad
                producto.save()

                detalles_recibo.append({
                    'nombre': producto.nombre,
                    'cantidad': cantidad,
                    'precio': float(producto.precio_venta),
                    'subtotal': float(producto.precio_venta * cantidad)
                })

            return JsonResponse({
                'success': True,
                'venta_id': venta.id,
                'fecha_hora': venta.fecha_hora.strftime('%d/%m/%Y %H:%M:%S'),
                'tienda_nombre': tienda.nombre_tienda if hasattr(tienda, 'nombre_tienda') else 'Minimarket SoldOut',
                'cliente_nombre': cliente.nombre if cliente else 'Consumidor Final',
                'cliente_cedula': cliente.cedula_o_nit if cliente else 'N/A',
                'metodo_pago': metodo_pago,
                'total': float(total_venta),
                'efectivo_recibido': efectivo_recibido,
                'cambio': cambio,
                'detalles': detalles_recibo
            })

        except Exception as e:
            return JsonResponse({'success': False, 'error': str(e)})

    context = {
        'productos': productos,
        'clientes': clientes,
    }
    return render(request, 'pos.html', context)


def buscar_producto_codigo(request):
    codigo = request.GET.get('codigo', '')
    tienda = obtener_tienda_usuario(request)
    try:
        producto = Producto.objects.get(codigo_barras=codigo, tienda=tienda)
        data = {
            'success': True,
            'id': producto.id,
            'nombre': producto.nombre,
            'precio': float(producto.precio_venta),
            'stock': producto.stock_actual
        }
    except Producto.DoesNotExist:
        data = {'success': False}
    return JsonResponse(data)


# --- CRUD DE INVENTARIO (Aislado por Tienda) ---
def lista_inventario(request):
    tienda = obtener_tienda_usuario(request)
    productos = Producto.objects.filter(tienda=tienda)
    return render(request, 'inventario.html', {'productos': productos})

def crear_producto(request):
    tienda = obtener_tienda_usuario(request)
    if request.method == 'POST':
        codigo_barras = request.POST.get('codigo_barras')
        nombre = request.POST.get('nombre')
        precio_venta = request.POST.get('precio_venta')
        stock_actual = request.POST.get('stock_actual')
        
        Producto.objects.update_or_create(
            tienda=tienda,
            codigo_barras=codigo_barras,
            defaults={
                'nombre': nombre,
                'precio_venta': precio_venta,
                'stock_actual': stock_actual
            }
        )
    return redirect('inventario')

def editar_producto(request, pk):
    tienda = obtener_tienda_usuario(request)
    producto = get_object_or_404(Producto, pk=pk, tienda=tienda)
    if request.method == 'POST':
        producto.nombre = request.POST.get('nombre')
        producto.codigo_barras = request.POST.get('codigo_barras')
        producto.precio_venta = request.POST.get('precio_venta')
        producto.stock_actual = request.POST.get('stock_actual')
        producto.save()
    return redirect('inventario')

def eliminar_producto(request, pk):
    tienda = obtener_tienda_usuario(request)
    producto = get_object_or_404(Producto, pk=pk, tienda=tienda)
    if request.method == 'POST':
        producto.delete()
    return redirect('inventario')

def detalle_factura_json(request, venta_id):
    tienda = obtener_tienda_usuario(request)
    try:
        venta = Venta.objects.get(id=venta_id, tienda=tienda)
        detalles = []
        for det in venta.detalles.all():
            detalles.append({
                'nombre': det.producto.nombre,
                'cantidad': det.cantidad,
                'subtotal': float(det.precio_unitario * det.cantidad)
            })
            
        data = {
            'success': True,
            'venta_id': venta.id,
            'fecha_hora': venta.fecha_hora.strftime('%d/%m/%Y %H:%M:%S'),
            'tienda_nombre': tienda.nombre_tienda if hasattr(tienda, 'nombre_tienda') else 'Minimarket SoldOut',
            'cliente_nombre': venta.cliente.nombre if venta.cliente else 'Consumidor Final',
            'cliente_cedula': venta.cliente.cedula_o_nit if venta.cliente else 'N/A',
            'metodo_pago': getattr(venta, 'metodo_pago', 'Efectivo'),
            'total': float(venta.total),
            'efectivo_recibido': float(venta.efectivo_recibido),
            'cambio': float(venta.cambio_devuelto),
            'detalles': detalles
        }
        return JsonResponse(data)
    except Venta.DoesNotExist:
        return JsonResponse({'success': False, 'error': 'Venta no encontrada'})

def logout_view(request):
    if 'tienda_nombre' in request.session:
        del request.session['tienda_nombre']
    if 'tienda_id' in request.session:
        del request.session['tienda_id']
    if 'usuario_id' in request.session:
        del request.session['usuario_id']
        
    logout(request)
    return redirect('login')