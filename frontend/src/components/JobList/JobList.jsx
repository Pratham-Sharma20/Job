import JobCard from "../JobCard/JobCard";
import "./JobList.css";

function JobList({ jobs, loading, loadingMessage, error, onRetry }) {
  if (loading) {
    return (
      <div className="status-container">
        <div className="spinner"></div>
        <p className="status">{loadingMessage || "Loading jobs..."}</p>
      </div>
    );
  }

  if (error) {
    return (
      <div className="status-container error-box">
        <p className="status error-text">⚠️ {error}</p>
        <p className="status-hint">
          If running locally, ensure your backend is running with <code>npm run dev:backend</code>.
        </p>
        {onRetry && (
          <button className="retry-btn" onClick={onRetry}>
            Retry Fetching
          </button>
        )}
      </div>
    );
  }

  if (jobs.length === 0) {
    return <p className="status">No jobs found.</p>;
  }

  return (
    <section className="jobs-grid">
      {jobs.map((job, index) => (
        <JobCard key={job._id || job.company + ":" + (job.job_id || index)} job={job} />
      ))}
    </section>
  );
}

export default JobList;
