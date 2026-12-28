import { useEffect, useState } from "react";
import Sidebar from "./components/Sidebar/Sidebar";
import Hero from "./components/Hero/Hero";
import JobList from "./components/JobList/JobList";
import Pagination from "./components/Pagination/Pagination";
import "./App.css";

function App() {
  const [jobs, setJobs] = useState([]);
  const [search, setSearch] = useState("");
  const [selectedCompanies, setSelectedCompanies] = useState(() =>
    new URLSearchParams(window.location.search).getAll("company").filter(Boolean)
  );
  const [uniqueCompanies, setCompanies] = useState([]);
  const [early, setEarly] = useState(false);
  const [totalPages, setTotalPages] = useState(0);
  const [retry, setRetry] = useState(0);
  const [startupsOnly, setStartupsOnly] = useState(false);
  const [remoteIndia, setRemoteIndia] = useState(false);
  const [loading, setLoading] = useState(true);
  const [loadingMessage, setLoadingMessage] = useState("Loading jobs...");
  const [error, setError] = useState(null);

  // Pagination state
  const [currentPage, setCurrentPage] = useState(1);
  const jobsPerPage = 12;

  useEffect(() => {
    const controller = new AbortController();
    const params = new URLSearchParams({
      page: currentPage, limit: jobsPerPage, facets: "1", q: search.trim(),
    });
    selectedCompanies.forEach(company => params.append("company", company));
    if (startupsOnly) params.set("startup", "1");
    if (remoteIndia) params.set("remote_india", "1");
    if (early) params.set("early", "1");

    async function load(base, timeout) {
      const signal = AbortSignal.any([controller.signal, AbortSignal.timeout(timeout)]);
      const response = await fetch(base + "/jobs?" + params, { signal });
      if (!response.ok) throw new Error("Server returned HTTP " + response.status);
      const result = await response.json();
      if (!Array.isArray(result.data) || !result.pagination) throw new Error("Invalid jobs response");
      if (controller.signal.aborted) return;
      const pages = result.pagination.total_pages;
      setCompanies(result.companies || []);
      setTotalPages(pages);
      setJobs(result.data);
      if (currentPage > Math.max(1, pages)) setCurrentPage(Math.max(1, pages));
    }

    const timer = setTimeout(async () => {
      const primary = import.meta.env.VITE_BACKEND_URL || "http://localhost:5000";
      setLoading(true);
      setError(null);
      setLoadingMessage("Loading jobs...");
      try {
        try {
          await load(primary, 10000);
        } catch (err) {
          if (controller.signal.aborted || !/localhost|127[.]0[.]0[.]1/.test(primary)) throw err;
          setLoadingMessage("Connecting to cloud server...");
          await load("https://job-1-c6d4.onrender.com", 45000);
        }
      } catch (err) {
        if (!controller.signal.aborted) setError("Could not load jobs. " + err.message);
      } finally {
        if (!controller.signal.aborted) setLoading(false);
      }
    }, search ? 250 : 0);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [currentPage, search, selectedCompanies, startupsOnly, remoteIndia, early, retry]);

  const changeFilter = setter => value => {
    setCurrentPage(1);
    setter(value);
  };

  return (
    <div className="app">
      <Sidebar
        companies={uniqueCompanies}
        early={early}
        setEarly={changeFilter(setEarly)}
        startupsOnly={startupsOnly}
        setStartupsOnly={changeFilter(setStartupsOnly)}
        remoteIndia={remoteIndia}
        setRemoteIndia={changeFilter(setRemoteIndia)}
        selectedCompanies={selectedCompanies}
        setSelectedCompanies={changeFilter(setSelectedCompanies)}
      />
      <main className="main">
        <Hero search={search} setSearch={changeFilter(setSearch)} />
        <JobList
          jobs={jobs}
          loading={loading}
          loadingMessage={loadingMessage}
          error={error}
          onRetry={() => setRetry(value => value + 1)}
        />

        {!loading && !error && jobs.length > 0 && (
          <Pagination
            currentPage={currentPage}
            totalPages={totalPages}
            onPageChange={setCurrentPage}
          />
        )}
      </main>
    </div>
  );
}

export default App;
