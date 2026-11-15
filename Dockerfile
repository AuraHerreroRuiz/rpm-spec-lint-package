FROM fedora:45

# Copying all contents of rpmbuild repo inside container
COPY . .

# Installing tools needed for rpmbuild
RUN dnf install -y rpm-build rpmdevtools rpmlint python3-dnf python3-libdnf5 dnf5-plugins

ENTRYPOINT ["python3.15", "/src/main.py"]
