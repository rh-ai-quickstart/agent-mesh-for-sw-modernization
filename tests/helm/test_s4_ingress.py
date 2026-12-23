import subprocess
import unittest
from pathlib import Path

import yaml

CHART = Path(__file__).resolve().parents[2] / "resources/helm"


def render(storage_override):
    namespace = "storage-ns"
    output = subprocess.check_output(
        [
            "helm",
            "template",
            "storage-test",
            str(CHART),
            "--namespace",
            namespace,
            "--set",
            storage_override,
        ],
        text=True,
    )
    return {
        (doc["kind"], doc["metadata"]["name"]): doc["spec"]
        for doc in yaml.safe_load_all(output)
        if doc
        and doc["kind"] in {"Deployment", "NetworkPolicy"}
        and doc["metadata"].get("namespace", namespace) == namespace
    }


class StorageIngressTest(unittest.TestCase):
    def test_bundled_storage_allows_only_its_s3_pod_port(self):
        resources = render(
            "aws-compatible-storage.fullnameOverride=custom-store,"
            "aws-compatible-storage.service.s3Port=8888"
        )
        storage = resources["Deployment", "custom-store"]
        policy = resources["NetworkPolicy", "custom-store-ingress"]
        self.assertEqual(policy["podSelector"], storage["selector"])
        container_ports = storage["template"]["spec"]["containers"][0]["ports"]
        s3_port = next(p["containerPort"] for p in container_ports if p["name"] == "s3-api")
        self.assertEqual(policy["ingress"], [{"ports": [{"protocol": "TCP", "port": s3_port}]}])

    def test_external_storage_installs_no_storage_ingress_policy(self):
        resources = render("aws-compatible-storage.enabled=false")
        self.assertNotIn(("NetworkPolicy", "s4-ingress"), resources)


if __name__ == "__main__":
    unittest.main()
