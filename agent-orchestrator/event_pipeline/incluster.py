"""Minimal Kubernetes REST client for one agent pod. Standard library only; nothing runs on import.

What an agent may do is decided by the Role bound to its service account, not by this module.
"""
import http.client
import json
import os
from pathlib import Path
import ssl

ACCOUNT = Path("/var/run/secrets/kubernetes.io/serviceaccount")


class ApiError(RuntimeError):
    def __init__(self, method, path, status):
        super().__init__(f"KUBERNETES_API {method} {path} {status}")
        self.status = status


class InCluster:
    def __init__(self, connect=None, token=None):
        self.connect = connect or self._connect
        self.token = token or (lambda: (ACCOUNT / "token").read_text().strip())  # read again: the kubelet rotates it

    @staticmethod
    def _connect(timeout):
        return http.client.HTTPSConnection(os.environ["KUBERNETES_SERVICE_HOST"], int(os.environ["KUBERNETES_SERVICE_PORT"]),
                                           context=ssl.create_default_context(cafile=str(ACCOUNT / "ca.crt")), timeout=timeout)

    def _open(self, method, path, body, timeout):
        connection = self.connect(timeout)
        try:
            kind = "application/merge-patch+json" if method == "PATCH" else "application/json"
            connection.request(method, path, None if body is None else json.dumps(body),
                               {"Authorization": "Bearer " + self.token(), "Content-Type": kind})
            response = connection.getresponse()
            if response.status not in (200, 201):
                raise ApiError(method, path.partition("?")[0], response.status)
            return connection, response
        except BaseException:
            connection.close()
            raise

    def request(self, method, path, body=None):
        connection, response = self._open(method, path, body, 5)
        try:
            return json.loads(response.read())
        finally:
            connection.close()

    def follow_log(self, namespace, pod, opened=lambda: None):
        """New log lines until the stream ends. A quiet stream raises TimeoutError and the caller reopens it."""
        connection, response = self._open("GET", f"/api/v1/namespaces/{namespace}/pods/{pod}/log?follow=true&tailLines=0", None, 60)
        try:
            opened()
            while line := response.readline():
                yield line
        finally:
            connection.close()
