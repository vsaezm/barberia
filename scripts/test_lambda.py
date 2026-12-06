"""Prueba el código exacto de CloudFormation sin conectar a AWS."""
import json
import os
from pathlib import Path
import sys
import types
import unittest
from unittest.mock import Mock, patch


class ClientError(Exception):
    def __init__(self, code):
        self.response = {"Error": {"Code": code}}


class LambdaTest(unittest.TestCase):
    def setUp(self):
        template = (Path(__file__).resolve().parents[1] / "infra/cloud.yml").read_text(encoding="utf-8")
        block = template.split("        ZipFile: |\n", 1)[1].split("\n  ProcessLogs:", 1)[0]
        source = "\n".join(line[10:] for line in block.splitlines())
        self.table = Mock()
        boto = types.ModuleType("boto3")
        boto.resource = Mock(return_value=Mock(Table=Mock(return_value=self.table)))
        errors = types.ModuleType("botocore.exceptions")
        errors.ClientError = ClientError
        namespace = {}
        with patch.dict(sys.modules, {"boto3": boto, "botocore.exceptions": errors}), patch.dict(os.environ, {"TABLE_NAME": "test"}):
            exec(compile(source, "infra/cloud.yml:ZipFile", "exec"), namespace)
        self.handler = namespace["handler"]

    def record(self, **changes):
        data = {"tipo": "CITA_CREADA", "citaId": 10, "eventId": "test-event"}
        data.update(changes)
        return {"messageId": "message-1", "body": json.dumps(data)}

    def invoke(self, *records):
        return self.handler({"Records": list(records)}, None)

    def test_persistencia_condicional(self):
        self.assertEqual({"batchItemFailures": []}, self.invoke(self.record()))
        args = self.table.put_item.call_args.kwargs
        self.assertEqual("attribute_not_exists(eventId)", args["ConditionExpression"])
        self.assertEqual(10, args["Item"]["citaId"])
        self.assertEqual("PROCESADA", args["Item"]["estado"])

    def test_duplicado_se_confirma(self):
        self.table.put_item.side_effect = ClientError("ConditionalCheckFailedException")
        self.assertEqual({"batchItemFailures": []}, self.invoke(self.record()))

    def test_error_transitorio_se_reintenta(self):
        self.table.put_item.side_effect = ClientError("ProvisionedThroughputExceededException")
        self.assertEqual({"batchItemFailures": [{"itemIdentifier": "message-1"}]}, self.invoke(self.record()))

    def test_eventos_invalidos_no_se_persisten(self):
        for data in ({"citaId": 0}, {"citaId": True}, {"citaId": 1.5}, {"eventId": ""}, {"tipo": "OTRO"}):
            with self.subTest(data=data):
                self.assertTrue(self.invoke(self.record(**data))["batchItemFailures"])
        self.table.put_item.assert_not_called()

    def test_lote_parcial_no_reintenta_el_valido(self):
        invalid = {"messageId": "invalid", "body": "not-json"}
        self.assertEqual({"batchItemFailures": [{"itemIdentifier": "invalid"}]}, self.invoke(invalid, self.record()))
        self.table.put_item.assert_called_once()


if __name__ == "__main__":
    unittest.main()
