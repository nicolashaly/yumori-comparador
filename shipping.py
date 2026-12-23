"""Condiciones de despacho de cada tienda chilena, revisadas a mano en su sitio (portada, barra superior o política de envíos).

No se suman al precio: el despacho se cobra por pedido, depende de la comuna y el envío gratis depende del total del carro.
Se muestran aparte, como dato de la tienda. Lo que una tienda no publica en texto queda en None ("No informado"): no se inventa.
Las tiendas que no aparecen aquí no se pudieron revisar (bloquean nuestras consultas o estaban caídas).

Campos: desde = despacho más barato publicado (CLP), regiones = lo mismo fuera de la RM si la tienda lo distingue (None: solo informa el de la RM), gratis = compra mínima para envío gratis (CLP), donde = alcance de ese
mínimo, nota = otra condición relevante, fuente = página donde se leyó. Volver a revisar cada tanto y actualizar REVIEWED.
"""

REVIEWED = "2026-12-22"

SHIPPING = {
    "sokobox.cl": dict(desde=None, gratis=60000, donde="todo Chile", fuente="https://sokobox.cl/"),
    "nooki.cl": dict(desde=None, gratis=60000, donde="todo Chile", nota="Bajo ese monto, el costo depende de la comuna",
                     fuente="https://nooki.cl/policies/shipping-policy"),
    # la portada dice $60.000 sin aclarar el alcance y su política, $50.000 en la RM: se toma lo más exigente de cada una
    "coreanachile.cl": dict(desde=None, gratis=60000, donde="la Región Metropolitana", fuente="https://coreanachile.cl/"),
    "www.bombeauty.cl": dict(desde=None, gratis=50000, donde="todo Chile", nota="Bajo ese monto, el costo depende de la comuna",
                             fuente="https://www.bombeauty.cl/policies/shipping-policy"),
    "moonbow.cl": dict(desde=None, gratis=50000, donde="Santiago", fuente="https://moonbow.cl/"),
    "rakuencosmeticacoreana.cl": dict(desde=2990, gratis=55000, donde="todo Chile", nota="Zonas extremas, $4.590",
                                      fuente="https://rakuencosmeticacoreana.cl/pages/metodos-de-envios-y-valores"),
    "quecoreana.cl": dict(desde=2300, gratis=50000, donde="todo Chile", fuente="https://quecoreana.cl/"),
    "arumi.cl": dict(desde=None, gratis=50000, donde="todo Chile", nota="Retiro gratis en tienda", fuente="https://arumi.cl/"),
    "yeppo.cl": dict(desde=None, gratis=50000, donde="todo Chile", nota="Retiro gratis en tienda", fuente="https://yeppo.cl/"),
    "dermotienda.cl": dict(desde=None, gratis=59990, donde="todo Chile", nota="Retiro gratis en sus tiendas",
                           fuente="https://dermotienda.cl/"),  # las tarifas están en /policies/, que su robots.txt nos veta
    "www.koryobeauty.cl": dict(desde=None, gratis=15000, donde="comunas seleccionadas", fuente="https://www.koryobeauty.cl/"),
    "unniebeauty.cl": dict(desde=None, gratis=None, donde="", nota="El costo se calcula al pagar (Starken o Bluexpress)",
                           fuente="https://unniebeauty.cl/"),
    "www.farmaciasahumada.cl": dict(desde=None, gratis=39990, donde="", fuente="https://www.farmaciasahumada.cl/"),
    "www.farmaloop.cl": dict(desde=None, gratis=None, donde="", nota="Envío gratis en la primera compra", fuente="https://www.farmaloop.cl/"),
    "dbs.cl": dict(desde=2990, gratis=30000, donde="todo Chile", fuente="https://dbs.cl/"),
    "vierosecosmetics.cl": dict(desde=3400, regiones=None, gratis=None, donde="", nota="Valor aproximado a Santiago; a regiones depende del destino",
                                fuente="https://vierosecosmetics.cl/envios-y-politicas/"),
}
