# Examples

## Example data directory

`data_dir/` is the German demo association "Musikverein Zäme" (`zaeme demo`): six invented
members, five logins, fee invoices, payments and bookings for 2026, a working group, a budget and
two custom member fields. All modules are on except the online application. The logins are those
of the demo (see the [quick start](../README.md#local-development)).

Copy it before use, so the example here stays unchanged:

```bash
cp -r examples/data_dir ~/zaeme-example && .venv/bin/zaeme serve ~/zaeme-example
```

On first start Zäme creates a git repository inside the copy, so later changes are never committed
into the surrounding repository. You can also read the files directly:
`bean-check data_dir/ledger/main.beancount` validates the books.

To regenerate it after a format change:

```bash
rm -rf examples/data_dir && .venv/bin/zaeme demo examples/data_dir && rm -rf examples/data_dir/.git examples/data_dir/.zaeme
```

## Example module

`zaeme-module-hello/` is the smallest module outside Zäme's source tree: a Python package that
adds routes, a worker job, settings, translations and SPA pages (the board writes a greeting,
members see it on the start page). Start your own module from it with the guide
[docs/MODULES-AUTHORS.md](../docs/MODULES-AUTHORS.md). Its tests:
`cd examples/zaeme-module-hello && ../../.venv/bin/pytest`.
