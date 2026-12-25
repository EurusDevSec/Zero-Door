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

    @patch.object(m, 'check_parent_limits')
    def test_cold_boot_retries_connection_refused(self, limits):
        with patch.object(m, 'kube', side_effect=[RuntimeError('connection was refused'), 'node/server', 'Ready']) as k, patch.object(m.time, 'sleep') as s:
            m.wait_cluster()
            self.assertEqual(k.call_count, 3)
            s.assert_called_once_with(3)

    @patch.object(m, 'check_parent_limits')
    def test_cold_boot_retries_service_unavailable(self, limits):
        unavailable = RuntimeError("Error from server (ServiceUnavailable): "
                                   "the server is currently unable to handle the request (get nodes)")
        with patch.object(m, 'kube', side_effect=[unavailable, 'node/server', 'Ready']) as kube, \
             patch.object(m.time, 'sleep') as sleep:
            m.wait_cluster()
            self.assertEqual(kube.call_count, 3)
            sleep.assert_called_once_with(3)

    @patch.object(m, 'check_parent_limits')
    def test_cold_boot_discovery_truncates_status_code(self, limits):
        # cli() preserves only the first 600 characters of repeated discovery errors.
        error = RuntimeError("couldn't get current server API group list: "
                             "the server is currently unable to handle the request")
        with patch.object(m, 'kube', side_effect=[error, 'node/server', 'Ready']), patch.object(m.time, 'sleep') as sleep:
            m.wait_cluster()
            sleep.assert_called_once_with(3)

    def test_cold_boot_does_not_retry_authorization_failure(self):
        with patch.object(m, 'kube', side_effect=RuntimeError('Forbidden')) as k, patch.object(m.time, 'sleep') as s:
            with self.assertRaises(RuntimeError):
                m.wait_cluster()
            self.assertEqual(k.call_count, 1)
            s.assert_not_called()

    missing = 'cat: /sys/fs/cgroup/kubepods/memory.max: No such file or directory'

    def test_cold_boot_requires_both_cgroups_before_node_wait(self):
        responses = ['1024', 'max', RuntimeError(self.missing), '1024', 'max', '1024']
        with patch.object(m, 'cli', side_effect=responses) as cli, patch.object(m.time, 'sleep') as sleep, \
             patch.object(m, 'kube') as kube:
            m.wait_cluster()
            sleep.assert_called_once_with(3)
            self.assertEqual([c.args[0][2] for c in cli.call_args_list if c.args[0][1]=='exec'], list(m.NODES[:2])*2)
            self.assertEqual(kube.call_args.args[0], 'wait')

    def test_cold_boot_cgroup_missing_at_deadline_stops(self):
        with patch.object(m, 'kube'), patch.object(m.time, 'monotonic', side_effect=[0, 180]), \
             patch.object(m, 'cli', side_effect=['1024', RuntimeError(self.missing)]), patch.object(m.time, 'sleep') as sleep:
            with self.assertRaisesRegex(RuntimeError, 'No such file'):
                m.wait_cluster()
            sleep.assert_not_called()

    def test_cold_boot_cgroup_access_error_or_small_limit_stops(self):
        for error in [RuntimeError('Permission denied'), RuntimeError('other: No such file or directory'), '512']:
            with self.subTest(error=error), patch.object(m, 'kube'), patch.object(m.time, 'sleep') as sleep, \
                 patch.object(m, 'cli', side_effect=['1024', error]):
                with self.assertRaises(RuntimeError):
                    m.wait_cluster()
                sleep.assert_not_called()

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
