import React from 'react';
import { BrowserRouter as Router, Navigate, Route, Routes } from 'react-router-dom';
import { ThemeProvider } from '@mui/material/styles';
import { CssBaseline } from '@mui/material';
import theme from './styles/theme';
import { LocaleBootstrap } from 'service/locale/LocaleBootstrap';
import SetupPage from './pages/setupPage';
import SetupLicensePage from './pages/setupPage/setupLicensePage';
import LicenseGuard from 'containers/licenseGuard';
import SetupGuard from 'containers/setupGuard';
import FeedbackPromptGuard from 'containers/feedbackPrompt';
import AppShell from 'containers/appShell';
import WelcomePage from './pages/welcomePage';
import StrategyListPage from './pages/strategyListPage';
import StrategyDesignPage from './pages/strategyDesignPage';
import ScanPage from './pages/scanPage';
import TagListPage from './pages/tagPage';
import DataContractListPage from './pages/dataContractPage';
import MarketRulesPage from './pages/marketRulesPage/marketRulesPage';
import DataSourceListPage from './pages/dataSourcePage';
import SeriesRelationListPage, {
  SeriesRelationDetailPage,
} from './pages/seriesRelationPage';
import DashboardListPage from './pages/dashboardPage';
import PostProcessPage from './pages/postProcessPage';
import SettingsPage from './pages/settingsPage';
import UpdatePage from './pages/updatePage';
import WhatWeWillTrackPage from './pages/whatWeWillTrackPage';
import UpdateCompletion from 'containers/updateCompletion';
import {
  UiPrototypeCatalogShell,
  UiPrototypeCategoryPage,
  UiPrototypeIndexPage,
} from './pages/uiPrototype';

function App() {
  return (
    <ThemeProvider theme={theme}>
      <CssBaseline />
      <LocaleBootstrap>
      <Router future={{ v7_startTransition: true, v7_relativeSplatPath: true }}>
        <Routes>
          <Route path="/setup/license" element={<SetupLicensePage />} />
          <Route element={<LicenseGuard />}>
          <Route
            path="/setup"
            element={<SetupPage />}
          />
          <Route path="/update" element={<UpdatePage />} />
          <Route path="/what-we-will-track" element={<WhatWeWillTrackPage />} />
          <Route
            element={(
              <SetupGuard>
                <FeedbackPromptGuard>
                  <UpdateCompletion>
                    <AppShell />
                  </UpdateCompletion>
                </FeedbackPromptGuard>
              </SetupGuard>
            )}
          >
            <Route path="/welcome" element={<WelcomePage />} />
            <Route
              path="/strategy-workbench/*"
              element={<Navigate to="/strategy-design" replace />}
            />
            <Route
              path="/strategy-workbench"
              element={<Navigate to="/strategy-design" replace />}
            />
            <Route path="/strategy-design">
              <Route index element={<StrategyListPage />} />
              <Route path="*" element={<StrategyDesignPage />} />
            </Route>
            <Route
              path="/scan"
              element={<ScanPage />}
            />
            <Route
              path="/decision"
              element={<Navigate to="/strategy-design" replace />}
            />
            <Route
              path="/decision/play"
              element={<Navigate to="/strategy-design" replace />}
            />
            <Route
              path="/advanced/data-sources"
              element={<DataSourceListPage />}
            />
            <Route
              path="/advanced/data-contracts"
              element={<DataContractListPage />}
            />
            <Route
              path="/advanced/market-rules"
              element={<MarketRulesPage />}
            />
            <Route
              path="/advanced/tags"
              element={<TagListPage />}
            />
            <Route path="/advanced/series-relation">
              <Route index element={<SeriesRelationListPage />} />
              <Route path="*" element={<SeriesRelationDetailPage />} />
            </Route>
            <Route
              path="/advanced/dashboard"
              element={<DashboardListPage />}
            />
            <Route
              path="/advanced/post-process"
              element={<PostProcessPage />}
            />
            <Route
              path="/advanced"
              element={<Navigate to="/advanced/tags" replace />}
            />
            <Route
              path="/tags"
              element={<Navigate to="/advanced/tags" replace />}
            />
            <Route path="/settings/*" element={<SettingsPage />} />
            {/* 隐形 UI 图鉴 — 不进导航；手输 /dev/ui */}
            <Route path="/dev/ui" element={<UiPrototypeCatalogShell />}>
              <Route index element={<UiPrototypeIndexPage />} />
              <Route path=":categoryId" element={<UiPrototypeCategoryPage />} />
            </Route>
          </Route>
          <Route path="*" element={<Navigate to="/welcome" replace />} />
          </Route>
        </Routes>
      </Router>
      </LocaleBootstrap>
    </ThemeProvider>
  );
}

export default App;
