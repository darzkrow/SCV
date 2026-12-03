"""Helpers para parsear y validar parámetros de consulta HTTP de forma segura."""


def parse_positive_int(raw_value, default: int, max_value: int | None = None) -> int:
    """
    Convierte raw_value a entero >= 1.
    Lanza ValueError si no es un entero válido o es < 1.
    """
    if raw_value is None or raw_value == '':
        val = default
    else:
        val = int(raw_value)
    if val < 1:
        raise ValueError("El parámetro debe ser mayor o igual a 1.")
    if max_value is not None:
        val = min(val, max_value)
    return val


def parse_pagination_params(query_params, default_size: int = 20, max_size: int = 100) -> tuple[int, int]:
    """Retorna (page, page_size) validados (>= 1) o lanza ValueError."""
    page = parse_positive_int(query_params.get('page'), default=1)
    page_size = parse_positive_int(query_params.get('page_size'), default=default_size, max_value=max_size)
    return page, page_size
