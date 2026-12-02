
document.addEventListener("DOMContentLoaded", () => {
  const d = window.civicData;
  if (d && window.Chart) {
    Chart.defaults.font.family = "'DM Sans', sans-serif";
    Chart.defaults.color = "#7b877d";
    Chart.defaults.borderColor = "rgba(65,83,68,.12)";
    Chart.defaults.plugins.legend.labels.usePointStyle = true;
    Chart.defaults.plugins.legend.labels.boxWidth = 8;
    Chart.defaults.plugins.legend.labels.padding = 18;

    const statusColors = ["#D7A44C","#6E8F75","#6E8FA0","#3F7958","#C45C3D"];
    const commonLegend = {position:"bottom",labels:{font:{size:11}}};

    const statusEl = document.getElementById("statusChart");
    if (statusEl) new Chart(statusEl, {
      type:"doughnut",
      data:{labels:d.status,datasets:[{data:d.statusCounts,backgroundColor:statusColors,borderColor:"#fff",borderWidth:4,hoverOffset:9}]},
      options:{responsive:true,maintainAspectRatio:false,cutout:"68%",plugins:{legend:commonLegend,tooltip:{padding:12}}}
    });

    const trendEl = document.getElementById("trendChart");
    if (trendEl) new Chart(trendEl,{
      type:"line",
      data:{labels:d.trendLabels,datasets:[{label:"Complaints",data:d.trendCounts,borderColor:"#477B5B",backgroundColor:"rgba(71,123,91,.13)",fill:true,tension:.38,pointRadius:3,pointHoverRadius:6,pointBackgroundColor:"#477B5B",borderWidth:3}]},
      options:{responsive:true,maintainAspectRatio:false,interaction:{mode:"index",intersect:false},plugins:{legend:{display:false},tooltip:{padding:12}},scales:{x:{grid:{display:false},ticks:{font:{size:10},maxRotation:0}},y:{beginAtZero:true,grid:{color:"rgba(65,83,68,.10)"},ticks:{precision:0,font:{size:10}}}}}
    });

    const deptEl = document.getElementById("departmentChart");
    if (deptEl) new Chart(deptEl,{
      type:"bar",
      data:{labels:d.departments,datasets:[{label:"Complaints",data:d.departmentCounts,backgroundColor:["#477B5B","#6E8FA0","#D7A44C","#C45C3D","#88A18A","#A9B8AA"],borderRadius:7,maxBarThickness:34}]},
      options:{indexAxis:"y",responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false},tooltip:{padding:12}},scales:{x:{beginAtZero:true,grid:{color:"rgba(65,83,68,.10)"},ticks:{precision:0,font:{size:10}}},y:{grid:{display:false},ticks:{font:{size:11}}}}}
    });

    const priorityEl = document.getElementById("priorityChart");
    if (priorityEl) new Chart(priorityEl,{
      type:"bar",
      data:{labels:d.priorities,datasets:[{label:"Complaints",data:d.priorityCounts,backgroundColor:["#C45C3D","#D18A5D","#D7A44C","#6E8FA0"],borderRadius:7,maxBarThickness:42}]},
      options:{responsive:true,maintainAspectRatio:false,plugins:{legend:{display:false},tooltip:{padding:12}},scales:{x:{grid:{display:false},ticks:{font:{size:11}}},y:{beginAtZero:true,grid:{color:"rgba(65,83,68,.10)"},ticks:{precision:0,font:{size:10}}}}}
    });
  }

  const assignForm = document.getElementById("assignForm");
  if (assignForm) assignForm.addEventListener("submit", (e) => {
    e.preventDefault();
    const complaint = document.getElementById("assignComplaint").value;
    const officer = document.getElementById("assignOfficer").value;
    if (!complaint || !officer) return;
    const form = document.createElement("form");
    form.method = "POST";
    form.action = `/complaint/${complaint}/assign`;
    const input = document.createElement("input");
    input.type = "hidden"; input.name = "officer_id"; input.value = officer;
    form.appendChild(input); document.body.appendChild(form); form.submit();
  });
});
