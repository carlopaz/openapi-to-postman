# openapi-to-postman

Convierte especificaciones **OpenAPI 3.x** (JSON o YAML) en **colecciones de Postman v2.1** con pruebas básicas incluidas.

Parte de las herramientas abiertas de [Carlo Peace Studio](https://www.getly.store/es/store/carlo-peace-studio-mxc1iwbt?sref=carlo-peace-studio-mxc1iwbt): versión open-source del recurso *Conversor de OpenAPI a colección de Postman*.

## Qué hace

- Lee `openapi.json`, `openapi.yaml` o `openapi.yml`.
- Agrupa los endpoints por `tags`.
- Construye URL, `host`, `path`, `protocol`, parámetros de query y headers.
- Genera un cuerpo JSON de ejemplo resolviendo `$ref` locales a `#/components/schemas/...`.
- Añade a cada petición un script de pruebas de Postman: status `< 400` y respuesta `< 2000 ms`.
- Permite sobreescribir el servidor base con `--base-url`.

## Instalación

```bash
git clone https://github.com/carlopaz/openapi-to-postman.git
cd openapi-to-postman
python -m pip install -r requirements.txt
```

> Para especificaciones JSON, `PyYAML` es opcional; solo hace falta para YAML.

## Uso

```bash
python openapi_to_postman.py examples/petstore.json -o collection.json
python openapi_to_postman.py api.yaml --base-url https://sandbox.example.org/api
```

Salida: `OK: 3 requests written to collection.json`. Importa el archivo en Postman con **Import → Upload Files**.

## Ejemplo

`examples/petstore.json` incluye `GET /pets`, `POST /pets` (con `$ref` a `Pet`) y `GET /pets/{petId}`.

## Limitaciones conocidas

- Resuelve `$ref` locales (`#/...`); no descarga referencias externas.
- Los ejemplos se generan a partir de tipos y `example`/`default`; no validan esquemas.
- No gestiona autenticación (bearer, OAuth) ni variables de entorno de Postman.

## Roadmap

- [ ] Soporte de `securitySchemes` y variables de colección.
- [ ] Resolución de `$ref` externos.
- [ ] Tests automatizados con `pytest` sobre la salida generada.
- [ ] Publicación como paquete CLI.

## Contribuir

Consulta las plantillas y guía en [carlopaz/.github](https://github.com/carlopaz/.github) y abre un issue o pull request.

## Licencia

MIT — ver [LICENSE](LICENSE). Hecho con calma y propósito.
