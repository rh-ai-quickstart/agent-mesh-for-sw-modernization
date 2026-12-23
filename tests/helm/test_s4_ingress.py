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
                pod_labels = store["spec"]["template"]["metadata"]["labels"]
                namespace = store["metadata"].get("namespace", "storage-ns")
                policies = [
                    doc["spec"]
                    for doc in docs
                    if doc["kind"] == "NetworkPolicy"
                    and doc["metadata"].get("namespace", "storage-ns") == namespace
                    and "Ingress" in doc["spec"].get("policyTypes", ["Ingress"])
                    and doc["spec"]["podSelector"].get("matchLabels", {}).items()
                    <= pod_labels.items()
                ]
                s3_rule = {"ports": [{"protocol": "TCP", "port": "s3-api"}]}
                self.assertTrue(
                    any(
                        p["podSelector"] == selector and s3_rule in p.get("ingress", [])
                        for p in policies
                    )
                )
                for policy in policies:
                    for rule in policy.get("ingress", []):
                        self.assertTrue(rule.get("ports"), "S4 ingress allows all ports")
                        for port in rule["ports"]:
                            self.assertIn(port.get("port"), ("s3-api", 7480))
                            self.assertEqual(port.get("endPort", 7480), 7480)
                            self.assertEqual(port.get("protocol", "TCP"), "TCP")
                ports = store["spec"]["template"]["spec"]["containers"][0]["ports"]
                self.assertIn({"name": "s3-api", "containerPort": 7480, "protocol": "TCP"}, ports)

    def test_external_storage_installs_no_storage_ingress_policy(self):
        docs = render("aws-compatible-storage.enabled=false")
        policies = [doc["metadata"]["name"] for doc in docs if doc["kind"] == "NetworkPolicy"]
        self.assertNotIn("s4-ingress", policies)


if __name__ == "__main__":
    unittest.main()
