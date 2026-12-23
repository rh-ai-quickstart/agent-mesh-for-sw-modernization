import subprocess
import unittest
from pathlib import Path

import yaml

CHART = Path(__file__).resolve().parents[2] / "resources/helm"


def render(*overrides):
    command = ["helm", "template", "storage-test", str(CHART), "--namespace", "storage-ns"]
    for value in overrides:
        command.extend(["--set", value])
    output = subprocess.check_output(command, text=True)
    return [doc for doc in yaml.safe_load_all(output) if doc]


class StorageIngressTest(unittest.TestCase):
    def test_bundled_storage_allows_only_its_s3_pod_port(self):
        for overrides in (
            (),
            (
                "aws-compatible-storage.fullnameOverride=custom-store",
                "aws-compatible-storage.nameOverride=custom-storage",
                "aws-compatible-storage.service.s3Port=8888",
                "aws-compatible-storage.server.port=5111",
            ),
        ):
            with self.subTest(overrides=overrides):
                docs = render(*overrides)
                store = next(
                    doc
                    for doc in docs
                    if doc["kind"] == "Deployment"
                    and doc["metadata"].get("labels", {}).get("app.kubernetes.io/component")
                    == "storage"
                )
                selector = store["spec"]["selector"]
                policies = [
                    doc
                    for doc in docs
                    if doc["kind"] == "NetworkPolicy"
                    and doc["spec"]["podSelector"] == selector
                    and "Ingress" in doc["spec"]["policyTypes"]
                ]
                self.assertEqual(len(policies), 1)
                policy = policies[0]
                self.assertEqual(policy["metadata"].get("namespace", "storage-ns"), "storage-ns")
                self.assertEqual(
                    policy["spec"]["ingress"], [{"ports": [{"protocol": "TCP", "port": "s3-api"}]}]
                )
                ports = store["spec"]["template"]["spec"]["containers"][0]["ports"]
                self.assertIn({"name": "s3-api", "containerPort": 7480, "protocol": "TCP"}, ports)

    def test_external_storage_installs_no_storage_ingress_policy(self):
        docs = render("aws-compatible-storage.enabled=false")
        ingress = [
            doc
            for doc in docs
            if doc["kind"] == "NetworkPolicy" and "Ingress" in doc["spec"]["policyTypes"]
        ]
        self.assertEqual(ingress, [])


if __name__ == "__main__":
    unittest.main()
