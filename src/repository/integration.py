from http import HTTPStatus
from pathlib import Path

import requests
from requests.auth import HTTPBasicAuth

import process
from action import ActionRuntimeError
from action.message_parameters import MessageParameters
from errors import InternalError

GROUP_REPLACE_MAGIC_STRING = "{GROUP}"


class RPMRepo:
  def __init__(
    self, upload_url: str, user: str | None, password_token: str | None
  ):
    self.upload_url: str = self._parse_url(upload_url)
    self.repoCredentials = None
    if user is not None and password_token is not None:
      self.repoCredentials: HTTPBasicAuth | None = HTTPBasicAuth(
        username=user, password=password_token
      )

  def _parse_url(self, url: str) -> str:
    return self._add_package_group_to_url(url)

  def _add_package_group_to_url(self, url: str) -> str:
    try:
      dist_macro_result, _ = process.run(["rpmbuild", "--eval", "%{?dist}"])
      dist = dist_macro_result.replace(".", "").strip()
      return url.replace(GROUP_REPLACE_MAGIC_STRING, dist)
    except Exception as e:
      raise InternalError(
        str(e),
        parameters=MessageParameters("Error determining package group"),
      )

  def upload_package(self, path: Path):
    try:
      response = requests.put(
        url=self.upload_url, auth=self.repoCredentials, data=path.open("rb")
      )
      if not response.ok:
        match response.status_code:
          case HTTPStatus.BAD_REQUEST:
            raise PackageRejectedAsInvalidError(path, response)
          case HTTPStatus.CONFLICT:
            raise PackageAlreadyExistsError(path, response)
          case _:
            raise UnknownServerResponseError(path, response)
      else:
        print(f"Package uploaded: {path.stem}")
    except HTTPError as e:
      raise e
    except Exception as e:
      raise RPMRepoConnectionError(e)

  def upload_packages(self, path_containing_packages: Path):
    for package in path_containing_packages.glob("**/*.rpm"):
      self.upload_package(package)


class RPMRepoConnectionError(ActionRuntimeError):
  def __init__(self, error: BaseException):
    super().__init__(
      str(error),
      12,
      MessageParameters(title="Error while connecting to the RPM repository"),
    )


class HTTPError(ActionRuntimeError):
  def __init__(
    self, message_parameters: MessageParameters, response: requests.Response
  ):
    super().__init__(f"$Response: {response}", 13, message_parameters)


class UnknownServerResponseError(HTTPError):
  def __init__(self, file: Path, response: requests.Response) -> None:
    super().__init__(
      MessageParameters(
        "Unknown error returned by the repository", file=str(file)
      ),
      response=response,
    )


class PackageRejectedAsInvalidError(HTTPError):
  def __init__(self, file: Path, response: requests.Response) -> None:
    super().__init__(
      MessageParameters(
        "Package was rejected by the repository as invalid", file=str(file)
      ),
      response=response,
    )


class PackageAlreadyExistsError(HTTPError):
  def __init__(self, file: Path, response: requests.Response) -> None:
    super().__init__(
      MessageParameters(
        "Package already exists on the repository", file=str(file)
      ),
      response=response,
    )
