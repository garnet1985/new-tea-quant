import { useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { consumeUpdateCompletion, fetchUpdateStatus } from 'api/updateApi';
import { showToast } from 'ui/message/toast';

/**
 * 壳层：升级进行中则送去 /update；成功后恢复 session 并 toast。
 */
function UpdateCompletion({ children }) {
  const navigate = useNavigate();

  useEffect(() => {
    let alive = true;
    fetchUpdateStatus()
      .then((status) => {
        if (!alive) return;
        if (status?.in_progress) {
          const path = window.location.pathname || '';
          if (!path.startsWith('/update')) {
            navigate('/update', { replace: true });
          }
          return null;
        }
        return consumeUpdateCompletion();
      })
      .then((completion) => {
        if (!alive || !completion?.has_message || !completion.session) return;
        const route = String(completion.session.route || '').trim() || '/welcome';
        showToast({
          status: 'success',
          content: completion.session.target_version
            ? `已更新到 ${completion.session.target_version}`
            : '更新完成',
        });
        if (!window.location.pathname.startsWith(route.split('?')[0])) {
          navigate(route, { replace: true });
        }
      })
      .catch(() => {});
    return () => {
      alive = false;
    };
  }, [navigate]);

  return children;
}

export default UpdateCompletion;
