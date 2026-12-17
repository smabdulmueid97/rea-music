// rea-music — Supabase client config (public values only).
// The anon key below is the PUBLISHABLE key: it is designed to be embedded
// in a browser app and is limited by Row Level Security (users can only
// create/read their own anonymous jobs and upload to their own job folder).
// The service_role key is NEVER put in this file or in any client code.
window.REA_SUPABASE = {
  URL: "https://fiuvihmwkcxazfkqenpn.supabase.co",
  ANON_KEY: "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImZpdXZpaG13a2N4YXpma3FlbnBuIiwicm9sZSI6ImFub24iLCJpYXQiOjE3OTM2MDk5NDAsImV4cCI6MjEwOTE4NTk0MH0.GmiO6OjsBkW3ATgxJnCmTr3cvE4bbjKwfDtDMJ83dFs",
  JOBS_TABLE: "rea_jobs",
  UPLOADS_BUCKET: "rea_uploads"
};
