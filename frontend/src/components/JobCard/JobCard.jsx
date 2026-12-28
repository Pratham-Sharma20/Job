import "./JobCard.css";

function JobCard({ job }) {
  return (
    <div className="job-card">
      <div className="job-header">
        <h3>{job.title}</h3>
        <span>{job.company}</span>
      </div>

      <p className="location">{job.location || "Location not specified"}</p>
      {job.work_site === "Remote" && job.india_eligibility === "ELIGIBLE" && (
        <p className="location">Remote from India</p>
      )}
      {["Internship", "Entry level"].includes(job.career_stage) && (
        <p className="location">{job.career_stage}</p>
      )}
      <p className="source">Source: {job.source}</p>

      <a href={job.link || job.apply_link} target="_blank" rel="noreferrer">
        View Job →
      </a>
    </div>
  );
}

export default JobCard;
