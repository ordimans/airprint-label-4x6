FROM python:3.12-slim
RUN apt-get update \
 && apt-get install -y --no-install-recommends avahi-daemon cups-ipp-utils dbus fonts-liberation poppler-utils tzdata \
 && rm -rf /var/lib/apt/lists/*
COPY requirements.txt /
RUN pip install --no-cache-dir -r /requirements.txt
# With an attributes file (-a), ippeveprinter refuses -f and announces its default formats, which leave PDF out. That default is changed in
# the program itself (same length, padded with zeros). The build fails if an update changes this text.
RUN python -c "import pathlib, shutil; p = pathlib.Path(shutil.which('ippeveprinter')); d = p.read_bytes(); \
a = b'image/pwg-raster,image/urf\0'; b = b'application/pdf,image/urf\0\0'; assert d.count(a) in (1, 2) and len(a) == len(b); \
p.write_bytes(d.replace(a, b))"
COPY container/avahi-daemon.conf.in /etc/avahi/avahi-daemon.conf.in
COPY container/entrypoint.sh /entrypoint.sh
COPY app /app
COPY tests /tests
RUN chmod +x /entrypoint.sh /app/print_job.sh
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["/entrypoint.sh"]
