# Dummy Data Fixtures

This directory contains JSON fixtures that can be loaded into the Django development database.

## Loading the fixtures
```bash
# From the project root (where manage.py lives)
python manage.py loaddata tenants/fixtures/initial_data.json
```

The fixture creates:
- Two `Sede` entries (`HV-CEN` and `HV-EST`).
- Three `Departamento` entries linked to the respective `Sede`.
- Two `auth.User` accounts (`guardia1` and `admin`).

These records are intended for local development and testing only. They use dummy password hashes; you can set a real password with `python manage.py changepassword <username>`.

## Management command (optional)
A convenience command `load_dummy_data` is also provided. Run it with:
```bash
python manage.py load_dummy_data
```
It simply calls `loaddata` for the fixture above.
