import "./Sidebar.css";

function Sidebar({ companies = [], selectedCompanies = [], setSelectedCompanies,
  early, setEarly, startupsOnly, setStartupsOnly, remoteIndia, setRemoteIndia }) {
  const handleCheckboxChange = (company) => {
    if (selectedCompanies.includes(company)) {
      setSelectedCompanies(selectedCompanies.filter((c) => c !== company));
    } else {
      setSelectedCompanies([...selectedCompanies, company]);
    }
  };

  return (
    <aside className="sidebar">
      <h2>JobBoard</h2>
      <p>Early career & internship tracker</p>

      <div className="filter-section">
        <h3>Opportunities</h3>
        <label className="checkbox-label">
          <input type="checkbox" checked={early} onChange={e => setEarly(e.target.checked)} />
          <span className="checkbox-text">Internships &amp; entry level</span>
        </label>
        <label className="checkbox-label">
          <input type="checkbox" checked={startupsOnly} onChange={e => setStartupsOnly(e.target.checked)} />
          <span className="checkbox-text">Startup batch</span>
        </label>
        <label className="checkbox-label">
          <input type="checkbox" checked={remoteIndia} onChange={e => setRemoteIndia(e.target.checked)} />
          <span className="checkbox-text">Remote from India</span>
        </label>
      </div>

      {companies.length > 0 && (
        <div className="filter-section">
          <h3>Filter by Company</h3>
          <div className="checkbox-list">
            {companies.map((company) => (
              <label key={company} className="checkbox-label">
                <input
                  type="checkbox"
                  checked={selectedCompanies.includes(company)}
                  onChange={() => handleCheckboxChange(company)}
                />
                <span className="checkbox-text">{company}</span>
              </label>
            ))}
          </div>
        </div>
      )}
    </aside>
  );
}

export default Sidebar;
