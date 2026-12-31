export const EMPTY_JOB_FIELDS = {
  title: '',
  company: '',
  location: '',
  employment_type: '',
  salary: '',
  experience: '',
  description: '',
  requirements: '',
  benefits: '',
  dates: '',
  how_to_apply: '',
  contact: '',
};

export const EMPTY_FAQ_FIELDS = {
  cost: '',
  equity: '',
  schedule: '',
  location: '',
  eligibility: '',
  language: '',
  phone: '',
  email: '',
  telegram: '',
  website: '',
  support_hours: '',
  notes: '',
};

export function formatJobFields(raw) {
  const f = {};
  for (const key of Object.keys(EMPTY_JOB_FIELDS)) {
    f[key] = String(raw?.[key] || '').replace(/\r\n/g, '\n').trim();
  }

  const sections = [];
  const header = [];
  if (f.title) header.push(`🚀 ${f.title}`);
  if (f.company) header.push(f.company);
  const meta = [f.location, f.employment_type].filter(Boolean).join(' · ');
  if (meta) header.push(meta);
  if (header.length) sections.push(header.join('\n'));

  const highlights = [];
  if (f.salary) highlights.push(`💰 Salary / Terms: ${f.salary}`);
  if (f.experience) highlights.push(`🎯 Experience: ${f.experience}`);
  if (highlights.length) sections.push(highlights.join('\n'));

  const bodySections = [
    ['description', ''],
    ['requirements', '📋 Requirements'],
    ['benefits', '✨ What you get / Benefits'],
    ['dates', '📅 Key dates'],
    ['how_to_apply', '📝 How to apply'],
    ['contact', '📞 Contact'],
  ];
  for (const [key, heading] of bodySections) {
    if (!f[key]) continue;
    sections.push(heading ? `${heading}\n${f[key]}` : f[key]);
  }
  return sections.join('\n\n').trim();
}

export function formatFaq(rawFields, rawItems) {
  const f = {};
  for (const key of Object.keys(EMPTY_FAQ_FIELDS)) {
    f[key] = String(rawFields?.[key] || '').replace(/\r\n/g, '\n').trim();
  }

  const sections = [];

  const quick = [
    ['cost', 'Cost'],
    ['equity', 'Equity / Terms'],
    ['schedule', 'Schedule'],
    ['location', 'Location'],
    ['eligibility', 'Eligibility'],
    ['language', 'Language'],
  ]
    .filter(([k]) => f[k])
    .map(([k, label]) => `- ${label}: ${f[k]}`);
  if (quick.length) sections.push(`## Quick Facts\n${quick.join('\n')}`);

  const contact = [
    ['phone', 'Phone'],
    ['email', 'Email'],
    ['telegram', 'Telegram'],
    ['website', 'Website'],
    ['support_hours', 'Support hours'],
  ]
    .filter(([k]) => f[k])
    .map(([k, label]) => `- ${label}: ${f[k]}`);
  if (contact.length) sections.push(`## Contact\n${contact.join('\n')}`);

  const qaBlocks = (rawItems || [])
    .map((item) => {
      const q = String(item?.q || '').replace(/\r\n/g, '\n').trim();
      const a = String(item?.a || '').replace(/\r\n/g, '\n').trim();
      if (!q && !a) return '';
      return q ? `### ${q}\n${a}` : a;
    })
    .filter(Boolean);
  if (qaBlocks.length) sections.push(`## Questions & Answers\n\n${qaBlocks.join('\n\n')}`);

  if (f.notes) sections.push(`## Additional Notes\n${f.notes}`);
  if (!sections.length) return '';
  return `# Official FAQ\n\n${sections.join('\n\n')}`;
}
