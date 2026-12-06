from pathlib import Path

from action import action, logger
from repository import RPMRepo
from rpmkit.signer import Signer
from rpmkit.spec import Specfile

if __name__ == "__main__":
  with action.Action() as (workspace, inputs, outputs):
    sources_dir: Path | None = None
    if inputs.SOURCES_DIR is not None:
      sources_dir = Path(inputs.SOURCES_DIR)

    build_dir = Path(workspace).joinpath("build")
    build_dir.mkdir(exist_ok=True)

    spec = Specfile(
      spec=Path(inputs.SPEC_FILE),
      build_output_dir=build_dir,
      sources_dir=sources_dir,
    )

    with logger.LogGroup("Linting spec file"):
      spec.lint()

    with logger.LogGroup("Building spec"):
      outputs.rpm_directory, outputs.source_rpm_directory = spec.build()

    if inputs.GPG_SIGN_KEY is not None:
      signer = Signer(inputs.GPG_SIGN_KEY, inputs.GPG_KEY_PASSPHRASE)
      with logger.LogGroup("Signing rpms"):
        signer.sign_packages(outputs.rpm_directory)
      with logger.LogGroup("Singing source rpms"):
        signer.sign_packages(outputs.source_rpm_directory)

    if inputs.PACKAGE_UPLOAD_REPOSITORY_URL is not None:
      repository = RPMRepo(
        inputs.PACKAGE_UPLOAD_REPOSITORY_URL,
        inputs.UPLOAD_REPOSITORY_USER,
        inputs.UPLOAD_REPOSITORY_PASSWORD,
      )
      with logger.LogGroup("Uploading rpms"):
        repository.upload_packages(outputs.rpm_directory)
      if inputs.UPLOAD_SRPMS:
        with logger.LogGroup("Uploading Source RPMs"):
          repository.upload_packages(outputs.source_rpm_directory)
