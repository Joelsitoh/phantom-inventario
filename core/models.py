"""Modelos de la app core: e_Sede y e_Usuario (PLAN_SISTEMA sección 4)."""

from django.contrib.auth.models import AbstractUser, UserManager
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Q


class DocumentoNumerado(models.Model):
    """Base de los documentos con número correlativo PREFIJO-000001.

    El número se asigna con el id, dentro de la misma transacción en que se
    guarda el documento (PLAN_SISTEMA sección 4, «Numeración correlativa»).
    Mientras no se asigna queda vacío (NULL), y así no choca con el UNIQUE.
    """

    PREFIJO = ""
    numero = models.CharField("número", max_length=12, unique=True, null=True, blank=True, editable=False)

    class Meta:
        abstract = True

    def asignar_numero(self):
        if self.pk is None:
            raise ValueError("Primero hay que guardar el documento para numerarlo.")
        self.numero = f"{self.PREFIJO}-{self.pk:06d}"
        self.save(update_fields=["numero"])
        return self.numero

    def __str__(self):
        return self.numero or f"{self.PREFIJO}-(sin número)"


class Sede(models.Model):
    """Tienda de la cadena; cada una tiene su almacén (stock por sede)."""

    codigo = models.CharField("código", max_length=10, unique=True)
    nombre = models.CharField(max_length=100)
    direccion = models.CharField("dirección", max_length=200)
    ciudad = models.CharField(max_length=100)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ["nombre"]
        verbose_name = "sede"
        verbose_name_plural = "sedes"

    def __str__(self):
        return self.nombre

    @property
    def nombre_corto(self):
        """Para columnas angostas: «Phantom Jockey Plaza» → «Jockey Plaza» (todas las sedes son Phantom)."""
        return self.nombre.removeprefix("Phantom ").strip() or self.nombre


class Rol(models.TextChoices):
    ADMINISTRADOR = "ADMINISTRADOR", "Administrador"
    VENDEDOR = "VENDEDOR", "Vendedor"
    ALMACENERO = "ALMACENERO", "Almacenero"
    COMPRAS = "COMPRAS", "Encargado de Compras"


# RN14: estos roles trabajan solo en su sede, por eso la sede es obligatoria.
ROLES_CON_SEDE = [Rol.VENDEDOR, Rol.ALMACENERO]


class GestorUsuarios(UserManager):
    def create_superuser(self, username, email=None, password=None, **extra_fields):
        # El superusuario (panel técnico /admin) es un Administrador.
        extra_fields.setdefault("rol", Rol.ADMINISTRADOR)
        return super().create_superuser(username, email, password, **extra_fields)


class Usuario(AbstractUser):
    """Usuario del sistema. Usa el usuario de Django (contraseña cifrada, RNF01).

    first_name = nombres, last_name = apellidos, is_active = activo/inactivo.
    """

    dni = models.CharField(
        "DNI", max_length=8, unique=True,
        validators=[RegexValidator(r"^\d{8}$", "El DNI debe tener 8 dígitos.")],
    )
    rol = models.CharField(max_length=15, choices=Rol.choices)
    sede = models.ForeignKey(
        Sede, on_delete=models.PROTECT, null=True, blank=True, related_name="usuarios",
        help_text="Obligatoria para Vendedor y Almacenero.",  # RN14
    )

    REQUIRED_FIELDS = ["dni", "email"]
    objects = GestorUsuarios()

    class Meta:
        ordering = ["username"]
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"
        constraints = [
            models.CheckConstraint(condition=Q(rol__in=Rol.values), name="usuario_rol_valido"),
            models.CheckConstraint(condition=Q(dni__regex=r"^[0-9]{8}$"), name="usuario_dni_8_digitos"),
            models.CheckConstraint(
                condition=~Q(rol__in=ROLES_CON_SEDE) | Q(sede__isnull=False),
                name="usuario_sede_obligatoria_vendedor_almacenero",
            ),
        ]

    def clean(self):
        super().clean()
        if self.rol in ROLES_CON_SEDE and self.sede_id is None:
            raise ValidationError({"sede": "La sede es obligatoria para Vendedor y Almacenero."})

    @property
    def nombre_completo(self):
        return self.get_full_name() or self.username

    @property
    def nombre_corto(self):
        """Primer nombre y primer apellido (para tablas con poco espacio): «Diego Flores»."""
        partes = [(self.first_name or "").split()[:1], (self.last_name or "").split()[:1]]
        corto = " ".join(p[0] for p in partes if p)
        return corto or self.username

    @property
    def ve_todas_las_sedes(self):
        """RN14: Administrador y Encargado de Compras ven todas las sedes."""
        return self.rol not in ROLES_CON_SEDE

    def __str__(self):
        return f"{self.nombre_completo} ({self.get_rol_display()})"
