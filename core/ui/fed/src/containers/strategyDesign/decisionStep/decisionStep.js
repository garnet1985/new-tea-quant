import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Button, Message, Loading } from 'ui';
import { useLocation, useNavigate } from 'react-router-dom';
import { getStrategyDesignPath } from '../../../api/strategyApi';
import {
  deleteDecisionSession,
  fetchDecisionSessions,
  openDecisionSession,
} from '../../../api/decisionApi';
import { showToast } from 'ui';
import {
  DecisionPlaySession,
  DecisionReportPanel,
  DecisionSessionDialogs,
  pickRememberedSession,
  unfinishedSessions,
} from 'containers/decision';
import { isHttpStatusError } from 'service/request';
import { isDecisionStepReady } from '../constants/strategyDesignSteps';
import { useStrategyDesignSession } from '../strategyDesignContext';
import { useStrategyDesignWorkbenchContext } from '../strategyDesignWorkbenchContext';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import { parseWorkbenchVersionNumber } from '../../../service/workbenchVersionId';

function errorMessage(err, fallback) {
  if (isHttpStatusError(err) && err.message) return err.message;
  return String(err?.message || fallback);
}

function resolveDecisionVersionId(listedVid, display) {
  const listedN = parseWorkbenchVersionNumber(listedVid);
  if (listedN > 0) return String(listedN);
  const shownN = parseWorkbenchVersionNumber(display);
  return shownN > 0 ? String(shownN) : '';
}

const LOCALE_PREFIX = 'ui.decision.';

function StrategyDesignDecisionStep() {
  const { t } = useLocaleMessages(LOCALE_PREFIX);
  const navigate = useNavigate();
  const location = useLocation();
  const wb = useStrategyDesignWorkbenchContext();
  const { session, patchSession } = useStrategyDesignSession();
  const ready = isDecisionStepReady(wb.stepStatus);
  const strategyName = wb.strategyName;
  const [sessionId, setSessionId] = useState('');
  const [versionId, setVersionId] = useState('');
  const [sessions, setSessions] = useState([]);
  const [booting, setBooting] = useState(true);
  const [bootError, setBootError] = useState('');
  const [busy, setBusy] = useState(false);
  const [panel, setPanel] = useState(null);
  const [reportOpen, setReportOpen] = useState(false);

  const versionQuery = useMemo(
    () => (versionId ? { versionId } : {}),
    [versionId],
  );

  const syncDecisionStep = useCallback((listed) => {
    const done = Boolean(listed?.hasCompleted)
      || (listed?.sessions || []).some((row) => row.status === 'completed');
    const current = session.executionState?.stepStatus || {};
    const next = done ? 'done' : 'idle';
    if (current.decision === next) return;
    patchSession({
      executionState: {
        ...session.executionState,
        stepStatus: { ...current, decision: next },
      },
    });
  }, [patchSession, session.executionState]);

  const applyListed = useCallback((listed, fallbackVid) => {
    const vid = resolveDecisionVersionId(
      listed?.versionId,
      fallbackVid || wb.currentVersionDisplay,
    );
    setVersionId(vid);
    setSessions(listed?.sessions || []);
    syncDecisionStep(listed);
    return { listed, vid };
  }, [syncDecisionStep, wb.currentVersionDisplay]);

  const applyListedRef = useRef(applyListed);
  applyListedRef.current = applyListed;
  const tRef = useRef(t);
  tRef.current = t;

  const reloadListed = useCallback(async () => {
    const listed = await fetchDecisionSessions(strategyName, versionQuery);
    return applyListed(listed);
  }, [applyListed, strategyName, versionQuery]);

  useEffect(() => {
    if (!ready || !strategyName) {
      setBooting(false);
      setSessionId('');
      setSessions([]);
      return undefined;
    }
    if (wb.isLoadingSettings) {
      setBooting(true);
      return undefined;
    }
    let cancelled = false;
    setBooting(true);
    setBootError('');
    (async () => {
      try {
        const bootVid = resolveDecisionVersionId('', wb.currentVersionDisplay);
        const listed = await fetchDecisionSessions(
          strategyName,
          bootVid ? { versionId: bootVid } : {},
        );
        if (cancelled) return;
        const { listed: rows, vid } = applyListedRef.current(listed, bootVid);
        const remembered = pickRememberedSession(rows);
        if (remembered) {
          setSessionId(remembered);
          return;
        }
        const snap = await openDecisionSession(strategyName, {
          ...(vid ? { versionId: vid } : {}),
          newSession: true,
        });
        if (cancelled) return;
        setSessionId(String(snap.dmId || ''));
        const again = await fetchDecisionSessions(strategyName, vid ? { versionId: vid } : {});
        if (!cancelled) applyListedRef.current(again, vid);
      } catch (err) {
        if (!cancelled) {
          setBootError(errorMessage(
            err,
            tRef.current('ui.decision.step.open_failed', '无法打开决策模拟'),
          ));
        }
      } finally {
        if (!cancelled) setBooting(false);
      }
    })();
    return () => {
      cancelled = true;
    };
  }, [ready, strategyName, wb.currentVersionDisplay, wb.isLoadingSettings]);

  const goStep = useCallback((stepKey) => {
    if (!strategyName || !stepKey) return;
    navigate(getStrategyDesignPath(strategyName, stepKey), { state: location.state });
  }, [location.state, navigate, strategyName]);

  const startFresh = useCallback(async () => {
    if (!strategyName || busy) return;
    setBusy(true);
    setBootError('');
    try {
      const snap = await openDecisionSession(strategyName, {
        ...versionQuery,
        newSession: true,
      });
      setSessionId(String(snap.dmId || ''));
      setPanel(null);
      setReportOpen(false);
      await reloadListed();
    } catch (err) {
      setBootError(errorMessage(err, t('ui.decision.step.create_failed', '无法新建模拟回测')));
    } finally {
      setBusy(false);
    }
  }, [busy, reloadListed, strategyName, versionQuery, t]);

  const handleCompleted = useCallback(() => {
    reloadListed().catch(() => {});
  }, [reloadListed]);

  const selectSession = useCallback((dmId) => {
    const next = String(dmId || '').trim();
    if (!next) return;
    setSessionId(next);
    setPanel(null);
    setReportOpen(false);
  }, []);

  const openContinue = useCallback(async () => {
    if (!strategyName || busy) return;
    setBusy(true);
    try {
      const { listed } = await reloadListed();
      const open = unfinishedSessions(listed.sessions);
      if (open.length === 0) return;
      if (open.length === 1) {
        selectSession(open[0].dmId);
        return;
      }
      setPanel('continue');
    } catch (err) {
      setBootError(errorMessage(err, t('ui.decision.step.load_failed', '无法加载模拟回测')));
    } finally {
      setBusy(false);
    }
  }, [busy, reloadListed, selectSession, strategyName, t]);

  const openManage = useCallback(async () => {
    if (!strategyName || busy) return;
    setBusy(true);
    try {
      await reloadListed();
      setPanel('manage');
    } catch (err) {
      setBootError(errorMessage(err, t('ui.decision.step.load_failed', '无法加载模拟回测')));
    } finally {
      setBusy(false);
    }
  }, [busy, reloadListed, strategyName, t]);

  const deleteSession = useCallback(async (row) => {
    if (!strategyName || !row?.dmId) return;
    setBusy(true);
    try {
      await deleteDecisionSession(strategyName, row.dmId, versionQuery);
      showToast({ status: 'success', content: t('ui.decision.step.deleted', '已删除模拟回测 #{id}', { id: row.dmId }) });
      const { listed } = await reloadListed();
      if (String(row.dmId) !== String(sessionId)) return;
      const next = pickRememberedSession(listed);
      if (next) {
        setSessionId(next);
        return;
      }
      const snap = await openDecisionSession(strategyName, {
        ...versionQuery,
        newSession: true,
      });
      setSessionId(String(snap.dmId || ''));
      await reloadListed();
    } catch (err) {
      setBootError(errorMessage(err, t('ui.decision.step.delete_failed', '删除失败')));
    } finally {
      setBusy(false);
    }
  }, [reloadListed, sessionId, strategyName, versionQuery, t]);

  const unfinished = useMemo(() => unfinishedSessions(sessions), [sessions]);
  const continueDisabled = busy || unfinished.length === 0
    || (unfinished.length === 1 && String(unfinished[0].dmId) === String(sessionId));

  if (!ready) {
    const enumDone = wb.stepStatus?.enum === 'done';
    const portfolioDone = wb.stepStatus?.portfolio === 'done';
    return (
      <div className="ntq-design-decision-gate">
        <Message status="info">
          {t(
            'ui.decision.step.gate_body',
            '决策模拟依赖「机会盘点」和「投资模拟」都完成。价格回测不是前置条件。',
          )}
        </Message>
        <div className="ntq-design-decision-gate__actions">
          {!enumDone ? (
            <Button variant="primary" onClick={() => goStep('enum')}>
              {t('ui.decision.step.gate_enum', '去机会盘点')}
            </Button>
          ) : null}
          {!portfolioDone ? (
            <Button variant={enumDone ? 'primary' : 'glass'} onClick={() => goStep('portfolio')}>
              {t('ui.decision.step.gate_portfolio', '去投资模拟')}
            </Button>
          ) : null}
        </div>
      </div>
    );
  }

  if (booting) {
    return <Loading variant="inline" message={t('ui.decision.step.opening', '正在打开决策模拟…')} className="is-block" />;
  }

  if (bootError && !sessionId) {
    return (
      <Message status="error">
        {bootError}
      </Message>
    );
  }

  if (!sessionId) {
    return (
      <Message status="warning">
        {t('ui.decision.step.empty', '没有可用的模拟回测。')}
      </Message>
    );
  }

  return (
    <DecisionPlaySession
      strategyKey={strategyName}
      sessionId={sessionId}
      versionId={versionId}
      hideStrategyMeta
      onViewReport={() => setReportOpen(true)}
      onCompleted={handleCompleted}
      render={({ loading, error, inner, hud, snapshot, advancing }) => {
        if (loading) return <Loading variant="inline" message={t('ui.decision.step.loading', '正在加载模拟回测…')} className="is-block" />;
        if (error) {
          return (
            <Message status="error">{error}</Message>
          );
        }
        return (
          <div className={`ntq-design-decision-step${advancing ? ' is-advancing' : ''}${reportOpen ? ' is-report' : ''}`}>
            <div className="ntq-design-exec-panel ntq-design-decision-step__exec" data-ntq-help="decision-exec">
              <div className="ntq-design-exec-panel__title-row">
                <h3 className="ntq-design-exec-panel__title">
                  {t('ui.decision.step.panel_title', '执行面板 - 决策模拟')}
                  {snapshot?.dmId
                    ? t('ui.decision.step.session_suffix', ' · 模拟回测 #{id}', { id: snapshot.dmId })
                    : ''}
                </h3>
                <div
                  className="ntq-design-decision-step__actions"
                  data-ntq-help="decision-sessions"
                >
                  {reportOpen ? (
                    <Button
                      type="button"
                      variant="glass"
                      onClick={() => setReportOpen(false)}
                    >
                      {t('ui.decision.step.back_to_sim', '返回模拟回测')}
                    </Button>
                  ) : null}
                  <Button
                    type="button"
                    variant="glass"
                    disabled={continueDisabled}
                    onClick={openContinue}
                  >
                    {t('ui.decision.session.continue', '继续')}
                  </Button>
                  <Button
                    type="button"
                    variant="glass"
                    disabled={busy}
                    onClick={openManage}
                  >
                    {t('ui.decision.step.manage', '管理')}
                  </Button>
                  <Button
                    type="button"
                    variant="primary"
                    disabled={busy}
                    onClick={startFresh}
                  >
                    {t('ui.decision.step.new_session', '新建模拟回测')}
                  </Button>
                </div>
              </div>
              {bootError ? (
                <p className="ntq-design-exec-panel__error">{bootError}</p>
              ) : null}
              <div className="ntq-design-decision-step__clock">
                {hud}
              </div>
            </div>
            {inner}
            {reportOpen ? (
              <div className="ntq-design-decision-step__report">
                <DecisionReportPanel
                  strategyName={strategyName}
                  versionId={versionId}
                  sessionId={sessionId}
                  sessions={sessions}
                  workbenchSnapshot={session.workbenchSnapshot}
                />
              </div>
            ) : null}
            <DecisionSessionDialogs
              panel={panel}
              onClose={() => setPanel(null)}
              sessions={sessions}
              currentSessionId={sessionId}
              onSelect={selectSession}
              onDelete={deleteSession}
              busy={busy}
            />
          </div>
        );
      }}
    />
  );
}

export default StrategyDesignDecisionStep;
