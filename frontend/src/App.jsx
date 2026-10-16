import { useEffect, useState, useCallback } from "react";
import Sidebar from "./components/Sidebar/Sidebar";
import Hero from "./components/Hero/Hero";
import JobList from "./components/JobList/JobList";
import Pagination from "./components/Pagination/Pagination";
import "./App.css";

function App() {
  const [jobs, setJobs] = useState([]);
  const [search, setSearch] = useState("");
  const [selectedCompanies, setSelectedCompanies] = useState([]);
  const [loading, setLoading] = useState(true);
  const [loadingMessage, setLoadingMessage] = useState("Loading jobs...");
  const [error, setError] = useState(null);

  // Pagination state
  const [currentPage, setCurrentPage] = useState(1);
  const jobsPerPage = 12;

  const fetchJobs = useCallback(async () => {
    setLoading(true);
    setError(null);
    setLoadingMessage("Loading jobs...");

    const primaryUrl = import.meta.env.VITE_BACKEND_URL || "http://localhost:5000";
    const cloudFallbackUrl = "https://job-1-c6d4.onrender.com";

    const fetchEndpoint = async (baseUrl, timeoutMs) => {
      const controller = new AbortController();
      const timer = setTimeout(() => controller.abort(), timeoutMs);
      try {
        const res = await fetch(`${baseUrl}/jobs`, { signal: controller.signal });
        clearTimeout(timer);
        if (!res.ok) throw new Error(`Server returned HTTP ${res.status}`);
        const data = await res.json();
        if (!Array.isArray(data)) throw new Error("Invalid response format");
        return data;
      } catch (err) {
        clearTimeout(timer);
        throw err;
      }
    };

    try {
      // 1. Try configured backend URL
      const data = await fetchEndpoint(primaryUrl, 10000);
      setJobs(data);
      setLoading(false);
    } catch (err) {
      console.warn(`Primary backend (${primaryUrl}) unavailable:`, err.message);

      // 2. If primary was localhost and failed, try cloud fallback
      if (primaryUrl.includes("localhost") || primaryUrl.includes("127.0.0.1")) {
        setLoadingMessage(
          "Local backend not detected. Connecting to cloud server (may take ~30s on cold start)..."
        );
        try {
          const cloudData = await fetchEndpoint(cloudFallbackUrl, 45000);
          setJobs(cloudData);
          setLoading(false);
          return;
        } catch (cloudErr) {
          console.warn("Cloud fallback also unavailable:", cloudErr.message);
        }
      }

      setError(
        "Could not load jobs from backend. Make sure the backend server is running."
      );
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchJobs();
  }, [fetchJobs]);

  // Reset to first page when search or filter changes
  useEffect(() => {
    setCurrentPage(1);
  }, [search, selectedCompanies]);

  const uniqueCompanies = Array.from(new Set(jobs.map((job) => job.company))).sort();

  const filteredJobs = jobs.filter((job) => {
    // Check company filter
    if (selectedCompanies.length > 0 && !selectedCompanies.includes(job.company)) {
      return false;
    }
    
    // Check text search
    const text = `${job.company} ${job.title} ${job.location} ${job.source}`.toLowerCase();
    return text.includes(search.toLowerCase());
  });

  // Calculate pagination data
  const totalPages = Math.ceil(filteredJobs.length / jobsPerPage);
  const indexOfLastJob = currentPage * jobsPerPage;
  const indexOfFirstJob = indexOfLastJob - jobsPerPage;
  const currentJobs = filteredJobs.slice(indexOfFirstJob, indexOfLastJob);

  return (
    <div className="app">
      <Sidebar 
        companies={uniqueCompanies} 
        selectedCompanies={selectedCompanies} 
        setSelectedCompanies={setSelectedCompanies} 
      />
      <main className="main">
        <Hero search={search} setSearch={setSearch} />
        <JobList 
          jobs={currentJobs} 
          loading={loading} 
          loadingMessage={loadingMessage}
          error={error} 
          onRetry={fetchJobs} 
        />
        
        {!loading && !error && filteredJobs.length > 0 && (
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