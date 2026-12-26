import React, { useCallback, useEffect, useMemo } from 'react';
import { Navigate, Route, Routes, useLocation } from 'react-router-dom';
import PageLayout from 'ntq-ui/pageLayout';
import Column from 'ui/layout/column';
import Block from 'ui/layout/block';
import SideNav from 'ui/layout/sideNav';
import {
  fetchDatabaseSettings,
  fetchDataSettings,
  fetchMembershipSettings,
  MEMBERSHIP_CHANGED_EVENT,
  saveDatabaseSettings,
  saveDataSettings,
} from '../../api/settingsApi';
import { fetchMarketRulesOptions } from '../../api/strategyApi';
import {
  SettingsAgentPanel,
  SettingsAssistantPanel,
  SettingsCachePanel,
  SettingsDataPanel,
  SettingsDatabasePanel,
  SettingsFeedbackAndTracePanel,
  SettingsMembershipPanel,
  SettingsModuleSlotPanel,
  SettingsModulesPanel,
  SettingsSystemPanel,
} from './settingsPanels';
import {
  fetchSettingsNavSlot,
  navItemsFromSlot,
} from '../../api/modulesApi';
import { useLocaleMessages } from 'service/locale/useLocaleMessages';
import './settingsPage.scss';

const SETTINGS_LOCALE_PREFIX = 'ui.settings.';
const SETTINGS_NAV_PREFIX = `${SETTINGS_LOCALE_PREFIX}nav.`;

/** path 固定；label 为 locale 回退（BFF 未通时）。 */
const SETTINGS_TABS = [
  { id: 'membership', labelKey: `${SETTINGS_NAV_PREFIX}membership`, label: '会员', path: 'membership' },
  { id: 'modules', labelKey: `${SETTINGS_NAV_PREFIX}modules`, label: '模块', path: 'modules' },
  { id: 'system', labelKey: `${SETTINGS_NAV_PREFIX}system`, label: '安装与维护', path: 'system' },
  { id: 'database', labelKey: `${SETTINGS_NAV_PREFIX}database`, label: '数据库', path: 'database' },
  { id: 'ai', labelKey: `${SETTINGS_NAV_PREFIX}ai`, label: 'AI 配置', path: 'ai' },
  { id: 'agent', labelKey: `${SETTINGS_NAV_PREFIX}agent`, label: 'Agent 配置', path: 'agent' },
  { id: 'data', labelKey: `${SETTINGS_NAV_PREFIX}data`, label: '数据范围', path: 'data' },
  { id: 'cache', labelKey: `${SETTINGS_NAV_PREFIX}cache`, label: '缓存管理', path: 'cache' },
  { id: 'feedback', labelKey: `${SETTINGS_NAV_PREFIX}feedback`, label: '反馈与统计', path: 'feedback' },
];

const OFFICIAL_SETTINGS_PATHS = new Set(SETTINGS_TABS.map((tab) => tab.path));


function useSettingsSection(fallbackPath = 'membership') {
  const location = useLocation();
  return useMemo(() => {
    const tail = location.pathname.replace(/\/+$/, '').split('/').pop() || '';
    const found = SETTINGS_TABS.find((tab) => tab.path === tail);
    return found ? found.path : fallbackPath;
  }, [fallbackPath, location.pathname]);
}

function SettingsPage() {
  const [ntqExternalEnabled, setNtqExternalEnabled] = React.useState(true);
  const defaultSettingsPath = ntqExternalEnabled ? 'membership' : 'modules';
  const section = useSettingsSection(defaultSettingsPath);

  const [loading, setLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState('');
  const [saveError, setSaveError] = React.useState('');
  const [saveOk, setSaveOk] = React.useState('');
  const [saving, setSaving] = React.useState(false);
  const [databaseType, setDatabaseType] = React.useState('duckdb');
  const [databaseName, setDatabaseName] = React.useState('');
  const [duckdbDomains, setDuckdbDomains] = React.useState({});

  const [dataLoading, setDataLoading] = React.useState(true);
  const [dataLoadError, setDataLoadError] = React.useState('');
  const [dataSaveError, setDataSaveError] = React.useState('');
  const [dataSaveOk, setDataSaveOk] = React.useState('');
  const [dataSaving, setDataSaving] = React.useState(false);
  const [defaultStartDate, setDefaultStartDate] = React.useState('');
  const [defaultMarketId, setDefaultMarketId] = React.useState('china_a_stock');
  const [marketRulesOptions, setMarketRulesOptions] = React.useState([
    { value: 'china_a_stock', label: '中国A股市场规则' },
  ]);
  const [assumedLatestCompletedDate, setAssumedLatestCompletedDate] = React.useState('');
  const [simulationResultsMaxStaleEnvs, setSimulationResultsMaxStaleEnvs] = React.useState('');

  const [protocolNav, setProtocolNav] = React.useState([]);
  const { t } = useLocaleMessages(SETTINGS_LOCALE_PREFIX);

  const fallbackMarketRulesOptions = useMemo(
    () => [{
      value: 'china_a_stock',
      label: t('ui.settings.data.market_fallback', '中国A股市场规则'),
    }],
    [t],
  );

  useEffect(() => {
    let cancelled = false;
    fetchSettingsNavSlot()
      .then((slotPayload) => {
        if (cancelled) return;
        const fromSlot = navItemsFromSlot(slotPayload.items || []).filter(
          (item) => !OFFICIAL_SETTINGS_PATHS.has(item.id),
        );
        setProtocolNav(fromSlot);
      })
      .catch(() => {
        if (!cancelled) setProtocolNav([]);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    const refreshNtqGate = () => {
      fetchMembershipSettings()
        .then((m) => {
          if (!cancelled) setNtqExternalEnabled(Boolean(m.ntq_external_enabled));
        })
        .catch(() => {
          if (!cancelled) setNtqExternalEnabled(true);
        });
    };
    refreshNtqGate();
    window.addEventListener(MEMBERSHIP_CHANGED_EVENT, refreshNtqGate);
    return () => {
      cancelled = true;
      window.removeEventListener(MEMBERSHIP_CHANGED_EVENT, refreshNtqGate);
    };
  }, []);

  const navItems = useMemo(() => {
    const official = SETTINGS_TABS
      .filter((tab) => ntqExternalEnabled || tab.path !== 'membership')
      .map((tab) => ({
        id: tab.path,
        label: t(tab.labelKey, tab.label),
        to: `/settings/${tab.path}`,
      }));
    return official.concat(
      protocolNav.map(({ id, label, to }) => ({ id, label, to })),
    );
  }, [ntqExternalEnabled, protocolNav, t]);

  const loadDatabase = useCallback(() => {
    setLoading(true);
    setLoadError('');
    fetchDatabaseSettings()
      .then((r) => {
        setDatabaseType(r.database_type);
        setDatabaseName(r.database);
        setDuckdbDomains(r.duckdb_domains || {});
      })
      .catch((e) => {
        setLoadError(
          e?.message || t('ui.settings.database.load_failed', '读取数据库配置失败'),
        );
      })
      .finally(() => setLoading(false));
  }, [t]);

  const loadDataSettings = useCallback(() => {
    setDataLoading(true);
    setDataLoadError('');
    Promise.all([fetchDataSettings(), fetchMarketRulesOptions()])
      .then(([r, marketOpts]) => {
        setDefaultStartDate(r.default_start_date || '');
        setDefaultMarketId(r.default_market_id || 'china_a_stock');
        setAssumedLatestCompletedDate(r.assumed_latest_completed_trading_date || '');
        setSimulationResultsMaxStaleEnvs(
          r.simulation_results_max_stale_envs != null
            ? String(r.simulation_results_max_stale_envs)
            : '',
        );
        setMarketRulesOptions(
          Array.isArray(marketOpts) && marketOpts.length > 0
            ? marketOpts
            : fallbackMarketRulesOptions,
        );
      })
      .catch((e) => {
        setDataLoadError(
          e?.message || t('ui.settings.data.load_failed', '读取数据配置失败'),
        );
      })
      .finally(() => setDataLoading(false));
  }, [fallbackMarketRulesOptions, t]);

  useEffect(() => {
    loadDatabase();
    loadDataSettings();
  }, [loadDatabase, loadDataSettings]);

  const handleSaveDatabase = () => {
    setSaveError('');
    setSaveOk('');
    setSaving(true);
    saveDatabaseSettings({ database_type: databaseType, database: databaseName.trim() })
      .then((r) => {
        setDatabaseType(r.database_type);
        setDatabaseName(r.database);
        setDuckdbDomains(r.duckdb_domains || {});
        setSaveOk(
          t(
            'ui.settings.database.saved',
            '已保存到 userspace/system/config/database/ 下的配置文件。重启 BFF 或相关进程后生效。',
          ),
        );
      })
      .catch((e) => {
        setSaveError(e?.message || t('ui.settings.common.save_failed', '保存失败'));
      })
      .finally(() => setSaving(false));
  };

  const handleSaveData = () => {
    setDataSaveError('');
    setDataSaveOk('');
    setDataSaving(true);
    saveDataSettings({
      default_start_date: defaultStartDate.trim(),
      default_market_id: defaultMarketId.trim(),
      assumed_latest_completed_trading_date: assumedLatestCompletedDate.trim(),
      simulation_results_max_stale_envs: simulationResultsMaxStaleEnvs.trim(),
    })
      .then((r) => {
        setDefaultStartDate(r.default_start_date || '');
        setDefaultMarketId(r.default_market_id || 'china_a_stock');
        setAssumedLatestCompletedDate(r.assumed_latest_completed_trading_date || '');
        setSimulationResultsMaxStaleEnvs(
          r.simulation_results_max_stale_envs != null
            ? String(r.simulation_results_max_stale_envs)
            : '',
        );
        setDataSaveOk(
          t('ui.settings.data.saved', '已保存到 userspace/system/config/data/data.json。'),
        );
      })
      .catch((e) => {
        setDataSaveError(e?.message || t('ui.settings.common.save_failed', '保存失败'));
      })
      .finally(() => setDataSaving(false));
  };

  return (
    <PageLayout
      className="settings-page"
      localePrefix={SETTINGS_LOCALE_PREFIX}
      breadcrumbsItems={[{
        label: t('ui.settings.page.breadcrumb_strategy', '制定策略'),
        to: '/strategy-design',
      }]}
      breadcrumbsCurrent={t('ui.settings.page.breadcrumb_current', '设置')}
      bannerTitle={t('ui.settings.page.title', '设置')}
      bannerDescription={t(
        'ui.settings.page.description',
        '会员、安装维护、数据库、AI、数据范围与反馈等系统偏好。',
      )}
    >
      <Column
        className="settings-page-layout"
        variant="sidebar"
        gap="md"
        align="stretch"
        stack
      >
        <Block
          className="settings-page-nav"
          surface="glass"
          bordered
          padding="sm"
          gap="none"
        >
          <SideNav
            variant="rail"
            radius="none"
            activeId={section}
            items={navItems}
            aria-label={t('ui.settings.page.nav_aria', '设置分类')}
          />
        </Block>

        <Block
          className="settings-page-panel"
          surface="glass"
          bordered
          padding="lg"
          gap="none"
        >
          <Routes>
            <Route index element={<Navigate to={defaultSettingsPath} replace />} />
            <Route
              path="membership"
              element={ntqExternalEnabled
                ? <SettingsMembershipPanel />
                : <Navigate to="/settings/modules" replace />}
            />
            <Route path="system" element={<SettingsSystemPanel />} />
            <Route
              path="database"
              element={(
                <SettingsDatabasePanel
                  loading={loading}
                  loadError={loadError}
                  saveError={saveError}
                  saveOk={saveOk}
                  saving={saving}
                  databaseType={databaseType}
                  databaseName={databaseName}
                  duckdbDomains={duckdbDomains}
                  onDatabaseTypeChange={setDatabaseType}
                  onDatabaseNameChange={setDatabaseName}
                  onSave={handleSaveDatabase}
                  onReload={loadDatabase}
                />
              )}
            />
            <Route
              path="data"
              element={(
                <SettingsDataPanel
                  loading={dataLoading}
                  loadError={dataLoadError}
                  saveError={dataSaveError}
                  saveOk={dataSaveOk}
                  saving={dataSaving}
                  defaultStartDate={defaultStartDate}
                  defaultMarketId={defaultMarketId}
                  marketRulesOptions={marketRulesOptions}
                  assumedLatestCompletedDate={assumedLatestCompletedDate}
                  simulationResultsMaxStaleEnvs={simulationResultsMaxStaleEnvs}
                  onDefaultStartDateChange={setDefaultStartDate}
                  onDefaultMarketIdChange={setDefaultMarketId}
                  onAssumedLatestCompletedDateChange={setAssumedLatestCompletedDate}
                  onSimulationResultsMaxStaleEnvsChange={setSimulationResultsMaxStaleEnvs}
                  onSave={handleSaveData}
                  onReload={loadDataSettings}
                />
              )}
            />
            <Route path="ai" element={<SettingsAssistantPanel />} />
            <Route path="agent" element={<SettingsAgentPanel />} />
            <Route path="cache" element={<SettingsCachePanel />} />
            <Route path="feedback" element={<SettingsFeedbackAndTracePanel />} />
            <Route path="modules" element={<SettingsModulesPanel />} />
            <Route path="trace" element={<Navigate to="/settings/feedback" replace />} />
            {protocolNav.map((item) => (
              <Route
                key={item.id}
                path={item.id}
                element={<SettingsModuleSlotPanel section={item.id} />}
              />
            ))}
            <Route path="*" element={<Navigate to={defaultSettingsPath} replace />} />
          </Routes>
        </Block>
      </Column>
    </PageLayout>
  );
}

export default SettingsPage;
