import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

SPEC = importlib.util.spec_from_file_location('profile', Path(__file__).resolve().parents[1] / 'infrastructure/scripts/local_lab_profile.py')
m = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(m)

class ProfileBoundaryTests(unittest.TestCase):
    def test_shared_vm_double_count_refused(self):
        with self.assertRaises(RuntimeError):
            m.check_budget({'nodes': [{'allocatable': {'cpu': '4', 'memory': '7101044Ki'}}] * 2})

    def test_partition_budget_accepted(self):
        m.check_budget({'nodes': [{'allocatable': {'cpu': '1', 'memory': '1858164Ki'}},
                                 {'allocatable': {'cpu': '2500m', 'memory': '2906740Ki'}}]})

    def test_old_seven_gb_partition_refused(self):
        with self.assertRaises(RuntimeError):
            m.check_budget({'nodes': [{'allocatable': {'cpu': '1', 'memory': '1858164Ki'}},
                                     {'allocatable': {'cpu': '2500m', 'memory': '3955316Ki'}}]})

    def test_hpa_prevents_profile_reset(self):
        with patch.object(m, 'objects', return_value=[{'metadata': {'name': 'active'}}]), patch.object(m, 'kube') as k:
            with self.assertRaises(RuntimeError):
                m.assert_idle()
            k.assert_not_called()

    def test_experiment_namespace_prevents_reset(self):
        with patch.object(m, 'objects', return_value=[]), patch.object(m, 'kube', return_value='{"items":[{"metadata":{"name":"active-trial"}}]}'):
            with self.assertRaises(RuntimeError):
                m.assert_idle()

    def test_wrong_docker_context_prevents_mutation(self):
        with patch.dict(m.os.environ, {}, clear=True), patch.object(m, 'cli', return_value='other-context') as c:
            with self.assertRaises(RuntimeError):
                m.inspect_nodes()
            self.assertEqual(c.call_args_list[0].args[0], ['docker', 'context', 'show'])
            self.assertEqual(c.call_count, 1)

    def test_cold_boot_retries_connection_refused(self):
        with patch.object(m, 'kube', side_effect=[RuntimeError('connection was refused'), 'node/server', 'Ready']) as k, patch.object(m.time, 'sleep') as s:
            m.wait_cluster()
            self.assertEqual(k.call_count, 3)
            s.assert_called_once_with(3)

    def test_cold_boot_retries_service_unavailable(self):
        unavailable = RuntimeError("Error from server (ServiceUnavailable): "
                                   "the server is currently unable to handle the request (get nodes)")
        with patch.object(m, 'kube', side_effect=[unavailable, 'node/server', 'Ready']) as kube, \
             patch.object(m.time, 'sleep') as sleep:
            m.wait_cluster()
            self.assertEqual(kube.call_count, 3)
            sleep.assert_called_once_with(3)

    def test_cold_boot_does_not_retry_authorization_failure(self):
        with patch.object(m, 'kube', side_effect=RuntimeError('Forbidden')) as k, patch.object(m.time, 'sleep') as s:
            with self.assertRaises(RuntimeError):
                m.wait_cluster()
            self.assertEqual(k.call_count, 1)
            s.assert_not_called()

    def test_parent_memory_cap_refused(self):
        with patch.object(m, 'cli', side_effect=['6214488064', '2993262592']):
            with self.assertRaises(RuntimeError):
                m.check_parent_limits()

    def test_scheduler_only_parent_accepted(self):
        with patch.object(m, 'cli', side_effect=['6214488064', 'max', '6214488064']) as c:
            m.check_parent_limits()
            self.assertEqual(c.call_count, 3)

    def test_scale_patch_has_concurrency_precondition(self):
        x = '{"metadata":{"resourceVersion":"123"},"spec":{"replicas":3}}'
        with patch.object(m, 'kube', return_value=x) as k:
            m.scale('target-app', 'frontend', 1)
            payload=m.json.loads(k.call_args_list[-1].args[-1])
            self.assertEqual(payload[0], {'op':'test','path':'/metadata/resourceVersion','value':'123'})
            self.assertEqual(payload[1], {'op':'replace','path':'/spec/replicas','value':1})

if __name__ == '__main__':
    unittest.main()
