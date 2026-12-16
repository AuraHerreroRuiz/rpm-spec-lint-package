import asyncio
import glob
from pathlib import Path

import gnupg
from gnupg import GPG

from action import logger
from action.errors import ActionRuntimeError
from action.message_parameters import MessageParameters
from process import ProcessStdStreamLogger


class Signer:
  def __init__(self, signing_key: str, key_passphrase: str | None) -> None:
    with logger.LogGroup("Importing signing key"):
      try:
        self.gpg: GPG = gnupg.GPG()
        import_result: gnupg.ImportResult = self.gpg.import_keys(
          signing_key, extra_args=None, passphrase=key_passphrase
        )
        print(f"Imported fingerprints: {import_result.fingerprints}")
        self.key_id: str = import_result.fingerprints[0]
        self.key_passphrase: str | None = key_passphrase
      except Exception as e:
        raise ImportSigningKeyError(e)

  def sign_packages(self, rpm_directory: Path):
    asyncio.run(self._add_signatures(rpm_directory))

  async def _add_signatures(self, rpm_directory: Path):
    extra_passphrase_argument = ""
    if self.key_passphrase is not None:
      extra_passphrase_argument = f" --passphrase='{self.key_passphrase}'"
    try:
      process = ProcessStdStreamLogger(
        [
          "rpmsign",
          "--define",
          "_gpg_sign_cmd_extra_args --batch --yes --pinentry-mode loopback"
          + extra_passphrase_argument,
          f"--key-id={self.key_id}",
          "--addsign",
        ]
        + glob.glob(str(rpm_directory.absolute()) + "/**/*.rpm", recursive=True)
      )
      await process.start()

      async for line in process.stdout_lines():
        print(line)

      async for line in process.stderr_lines():
        logger.warning(line)

      await process.wait()
    except Exception as e:
      raise SigningError(e)


class ImportSigningKeyError(ActionRuntimeError):
  def __init__(self, error: BaseException):
    super().__init__(
      str(error),
      10,
      MessageParameters(title="Error while importing private key"),
    )


class SigningError(ActionRuntimeError):
  def __init__(self, error: BaseException):
    super().__init__(
      str(error),
      11,
      MessageParameters(title="Error while signing package"),
    )
