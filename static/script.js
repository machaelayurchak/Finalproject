const rosterBody = document.querySelector("#rosterTable tbody");
const statsBody = document.querySelector("#statsTable tbody");
const reloadButton = document.getElementById("reloadButton");
const statusText = document.getElementById("statusText");

function safeText(value) {
	return value === null || value === undefined || value === "" ? "-" : String(value);
}

function renderRoster(players) {
	rosterBody.innerHTML = "";

	if (!players.length) {
		rosterBody.innerHTML = '<tr><td colspan="5">No roster data found.</td></tr>';
		return;
	}

	const rows = players
		.map(
			(player) => `
				<tr>
					<td>${safeText(player.name)}</td>
					<td>${safeText(player.number)}</td>
					<td>${safeText(player.academic_year)}</td>
					<td>${safeText(player.hometown)}</td>
					<td>${safeText(player.highschool)}</td>
				</tr>
			`
		)
		.join("");

	rosterBody.innerHTML = rows;
}

function renderStats(players) {
	statsBody.innerHTML = "";

	if (!players.length) {
		statsBody.innerHTML = '<tr><td colspan="12">No stats data found.</td></tr>';
		return;
	}

	const rows = players
		.map(
			(player) => `
				<tr>
					<td>${safeText(player.player_name)}</td>
					<td>${safeText(player.games_played)}</td>
					<td>${safeText(player.games_started)}</td>
					<td>${safeText(player.minutes)}</td>
					<td>${safeText(player.points)}</td>
					<td>${safeText(player.rebounds)}</td>
					<td>${safeText(player.assists)}</td>
					<td>${safeText(player.steals)}</td>
					<td>${safeText(player.blocks)}</td>
					<td>${safeText(player.field_goal_pct)}</td>
					<td>${safeText(player.three_point_pct)}</td>
					<td>${safeText(player.free_throw_pct)}</td>
				</tr>
			`
		)
		.join("");

	statsBody.innerHTML = rows;
}

async function fetchJson(url, options) {
	const response = await fetch(url, options);
	if (!response.ok) {
		throw new Error(`Request failed: ${response.status}`);
	}
	return response.json();
}

async function loadData() {
	statusText.textContent = "Loading data...";

	try {
		const [rosterData, statsData] = await Promise.all([
			fetchJson("/api/roster"),
			fetchJson("/api/stats"),
		]);

		renderRoster(rosterData.players || []);
		renderStats(statsData.players || []);

		statusText.textContent = `Loaded ${rosterData.count || 0} roster rows and ${statsData.count || 0} stats rows.`;
	} catch (error) {
		statusText.textContent = `Error loading data: ${error.message}`;
	}
}

reloadButton.addEventListener("click", async () => {
	reloadButton.disabled = true;
	statusText.textContent = "Reloading database...";

	try {
		const reloadResult = await fetchJson("/api/reload", { method: "POST" });
		statusText.textContent = `Reload complete. Roster: ${reloadResult.roster_count}, Stats: ${reloadResult.stats_count}.`;
		await loadData();
	} catch (error) {
		statusText.textContent = `Reload failed: ${error.message}`;
	} finally {
		reloadButton.disabled = false;
	}
});

loadData();
