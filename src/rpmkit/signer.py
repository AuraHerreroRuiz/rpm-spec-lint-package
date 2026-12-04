import asyncio
import glob
from pathlib import Path

import gnupg

from action import logger
from action.errors import ActionRuntimeError
from action.message_parameters import MessageParameters
from process import ProcessStdStreamLogger


def sign_packages(
  signing_key: str, key_passphrase: str | None, rpm_directory: Path
):

  asyncio.run(
    _add_signatures(
      _import_key(signing_key, key_passphrase), rpm_directory, key_passphrase
    )
  )


def _import_key(input_key: str, passphrase: str | None) -> str:
  with logger.LogGroup("Importing signing key"):
    try:
      gpg = gnupg.GPG()
      import_result: gnupg.ImportResult = gpg.import_keys(
        input_key, extra_args=None, passphrase=passphrase
      )
      print(f"Imported fingerprints: {import_result.fingerprints}")
      return import_result.fingerprints[0]
    except Exception as e:
      raise ImportSigningKeyError(e)


async def _add_signatures(
  key_id: str, rpm_directory: Path, passphrase: str | None
):
  with logger.LogGroup("Signing packages"):
    try:
      process = ProcessStdStreamLogger(
        [
          "rpmsign",
          "--define",
          f"_gpg_sign_cmd_extra_args --batch --yes --pinentry-mode loopback --passphrase='{passphrase}'",
          f"--key-id={key_id}",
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
