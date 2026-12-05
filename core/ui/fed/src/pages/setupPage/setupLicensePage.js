import React, { useEffect, useState } from 'react';
import { Button, Icon, Message } from 'ui';
import { useNavigate } from 'react-router-dom';
import { acceptLicense, declineLicense, fetchLicenseAcceptance } from 'api/licenseApi';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import './setupLicensePage.scss';

const LOCALE_PREFIX = 'ui.setup.';

function SetupLicensePage() {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const navigate = useNavigate();
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [exiting, setExiting] = useState(false);
  const [error, setError] = useState('');
  const [logoFailed, setLogoFailed] = useState(false);
  const [disclaimerUrl, setDisclaimerUrl] = useState('');
  const [licenseUrl, setLicenseUrl] = useState('');

  useEffect(() => {
    let alive = true;
    fetchLicenseAcceptance()
      .then((status) => {
        if (!alive) return;
        if (status.disclaimerUrl) setDisclaimerUrl(status.disclaimerUrl);
        if (status.licenseUrl) setLicenseUrl(status.licenseUrl);
        if (status.accepted) {
          navigate('/welcome', { replace: true });
        }
      })
      .catch((err) => {
        if (!alive) return;
        setError(err?.message || t(
          'ui.setup.license.load_failed',
          '暂时无法获取条款状态，但是您仍可通过打开下面的页面阅读最新版条款。',
        ));
      })
      .finally(() => {
        if (!alive) return;
        setLoading(false);
      });
    return () => {
      alive = false;
    };
  }, [navigate, t]);

  const agree = () => {
    setError('');
    setBusy(true);
    acceptLicense()
      .then(() => {
        navigate('/welcome', { replace: true });
      })
      .catch((err) => {
        setError(err?.message || t('ui.setup.license.save_failed', '保存失败，请重试'));
        setBusy(false);
      });
  };

  const decline = () => {
    setError('');
    setBusy(true);
    setExiting(true);
    declineLicense().catch(() => {});
  };

  return (
    <div className="license-gate" role="dialog" aria-modal="true" aria-labelledby="license-gate-title">
      <div className="license-gate__scrim" aria-hidden />
      <div className="license-gate__panel">
        <div className="license-gate__brand">
          {logoFailed ? (
            <Icon name="tactic" size="xxl" />
          ) : (
            <img
              src="/logo.png"
              alt="New Tea Quant"
              className="license-gate__logo"
              onError={() => setLogoFailed(true)}
            />
          )}
        </div>
        <h1 id="license-gate-title" className="license-gate__title">
          {t('ui.setup.license.title', '您需要同意使用条款才能继续')}
        </h1>
        <div className="license-gate__copy ntq-muted">
          <p>
            {t(
              'ui.setup.license.body',
              '您需要同意使用条款，才能继续安装和使用新茶量化(New Tea Quant)。不同意将退出。',
            )}
          </p>
          {disclaimerUrl || licenseUrl ? (
            <p>
              {disclaimerUrl ? (
                <a className="ntq-link" href={disclaimerUrl} target="_blank" rel="noopener noreferrer">
                  {t('ui.setup.license.terms', '使用条款')}
                </a>
              ) : null}
              {disclaimerUrl && licenseUrl ? ' · ' : null}
              {licenseUrl ? (
                <a className="ntq-link" href={licenseUrl} target="_blank" rel="noopener noreferrer">
                  {t('ui.setup.license.license', '新茶量化(New Tea Quant)许可证')}
                </a>
              ) : null}
            </p>
          ) : null}
          <p>
            {t(
              'ui.setup.license.hint',
              '完整条款也可通过上方链接查看。条款更新后，会再次请您确认。',
            )}
          </p>
        </div>
        {error ? <Message status="error">{error}</Message> : null}
        {exiting ? (
          <Message status="info">
            {t('ui.setup.license.exiting', '未同意，正在退出。')}
          </Message>
        ) : null}
        <div className="license-gate__actions">
          <Button variant="ghost" disabled={busy || loading} onClick={decline}>
            {t('ui.setup.license.decline', '不同意并退出')}
          </Button>
          <Button variant="primary" disabled={busy || loading} onClick={agree}>
            {busy && !exiting
              ? t('ui.setup.license.saving', '保存中…')
              : t('ui.setup.license.agree', '同意并继续')}
          </Button>
        </div>
      </div>
    </div>
  );
}

export default SetupLicensePage;
