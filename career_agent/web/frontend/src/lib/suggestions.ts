// Task 15: local, static suggestion catalogs. These are UI assistance only —
// not live internet facts, not verified claims about any employer or role.
// Every field also accepts free text / "Other", so profiles are never
// restricted to these lists.

export const ROLE_SUGGESTIONS: string[] = [
  "Software Engineer",
  "Backend Engineer",
  "Frontend Engineer",
  "Full-Stack Developer",
  "Mobile App Developer",
  "Data Analyst",
  "Data Engineer",
  "Machine Learning Engineer",
  "DevOps Engineer",
  "Site Reliability Engineer",
  "QA Engineer",
  "Security Engineer",
  "Technical Support Engineer",
  "Solutions Engineer",
  "Technical Sales Engineer",
  "Sales Engineer",
  "Account Executive (Tech Sales)",
];

export const SKILL_SUGGESTIONS: string[] = [
  "Python",
  "Java",
  "JavaScript",
  "TypeScript",
  "SQL",
  "Git",
  "React",
  "Node.js",
  "Docker",
  "Kubernetes",
  "AWS",
  "Linux",
  "Data Structures & Algorithms",
  "System Design",
  "Excel",
  "Communication",
];

export const COMPANY_SUGGESTIONS: string[] = [
  "TCS",
  "Infosys",
  "Wipro",
  "Accenture",
  "Cognizant",
  "HCLTech",
  "Tech Mahindra",
  "Amazon",
  "Google",
  "Microsoft",
  "Flipkart",
  "Swiggy",
  "Zomato",
  "Razorpay",
  "PhonePe",
  "Freshworks",
  "Zoho",
  "Startup (early stage)",
];

export const INDIAN_CITIES: string[] = [
  "Bengaluru",
  "Hyderabad",
  "Pune",
  "Chennai",
  "Mumbai",
  "Delhi NCR",
  "Gurugram",
  "Noida",
  "Kolkata",
  "Ahmedabad",
  "Kochi",
  "Jaipur",
  "Indore",
  "Chandigarh",
  "Coimbatore",
];

export const LOCATION_CHOICES: string[] = [...INDIAN_CITIES, "Anywhere in India", "Remote", "Flexible"];

export const WORK_MODES = ["On-site", "Hybrid", "Remote", "Flexible"] as const;

export function filterSuggestions(catalog: readonly string[], query: string, exclude: readonly string[] = []): string[] {
  const q = query.trim().toLowerCase();
  const excluded = new Set(exclude.map((v) => v.toLowerCase()));
  return catalog.filter((item) => !excluded.has(item.toLowerCase()) && (q === "" || item.toLowerCase().includes(q)));
}
