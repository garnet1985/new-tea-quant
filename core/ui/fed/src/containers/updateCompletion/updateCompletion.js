import { useEffect, useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { consumeUpdateCompletion, fetchUpdateStatus } from 'api/updateApi';
import { showToast } from 'ui/message/toast';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';

const SHELL_PREFIX = 'ui.shell.';

/**
 * 壳层：升级进行中则送去 /update；成功后恢复 session 并 toast。
 */
function UpdateCompletion({ children }) {
  const navigate = useNavigate();
  const { t } = useLocaleMessages(SHELL_PREFIX);
  const tRef = useRef(t);
  tRef.current = t;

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
        const version = completion.session.target_version;
        const tr = tRef.current;
        showToast({
          status: 'success',
          content: version
            ? tr('ui.shell.update.done_version', '已更新到 {version}', { version })
            : tr('ui.shell.update.done', '更新完成'),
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
