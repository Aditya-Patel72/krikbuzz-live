/**
 * Live Scoreboard renderer (updates strictly from backend data & Socket.IO events).
 */
window.KrikbuzzScoreboard = (function () {
  const esc = (s) => window.KrikbuzzAuth.escapeHtml(s);

  function ballBadgeInfo(ball) {
    if (ball.isWicket) return { label: "W", cls: "ball-wicket" };
    if (ball.extrasType === "wide") return { label: `${ball.extraRuns}Wd`, cls: "ball-extra" };
    if (ball.extrasType === "noball") return { label: `${ball.runs}Nb`, cls: "ball-extra" };
    if (ball.extrasType === "bye") return { label: `${ball.extraRuns}B`, cls: "ball-extra" };
    if (ball.extrasType === "legbye") return { label: `${ball.extraRuns}Lb`, cls: "ball-extra" };
    if (ball.batterRuns === 6) return { label: "6", cls: "ball-six" };
    if (ball.batterRuns === 4) return { label: "4", cls: "ball-four" };
    return { label: String(ball.batterRuns ?? ball.runs ?? 0), cls: "" };
  }

  function renderFromMatch(match) {
    const sb = match.scoreboard || {};
    const batting = sb.batting_team || match.team_a || { name: "Team A", short_name: "TMA", logo: "A" };
    const bowling = sb.bowling_team || match.team_b || { name: "Team B", short_name: "TMB", logo: "B" };

    setText("match-title", match.name || "Live Match");
    setText("match-venue", match.venue || "Live Stadium");
    setText("match-status-badge", (match.status || "live").toUpperCase());

    setText("bat-team-initials", batting.logo || batting.short_name || "A");
    setText("bat-team-name", batting.name || "Batting Team");
    setText("bat-team-short", batting.short_name || "");
    setText("bowl-team-initials", bowling.logo || bowling.short_name || "B");
    setText("bowl-team-name", bowling.name || "Bowling Team");
    setText("bowl-team-short", bowling.short_name || "");

    const runs = sb.total_runs ?? 0;
    const wickets = sb.wickets ?? 0;
    const overs = sb.overs || "0.0";
    const rr = typeof sb.run_rate === "number" ? sb.run_rate.toFixed(2) : "0.00";

    setText("score-main", `${runs}/${wickets}`);
    setText("score-overs", `${overs} ov`);
    setText("score-innings", `Innings ${sb.innings || match.current_innings || 1}`);
    setText("stat-rr", rr);

    const chaseRow = document.getElementById("chase-stats");
    if (sb.target !== null && sb.target !== undefined) {
      if (chaseRow) chaseRow.classList.remove("hidden");
      setText("stat-target", String(sb.target));
      setText("stat-req", String(sb.runs_required ?? 0));
      setText("stat-rrr", sb.required_run_rate !== null && sb.required_run_rate !== undefined
        ? Number(sb.required_run_rate).toFixed(2)
        : "—");
    } else if (chaseRow) {
      chaseRow.classList.add("hidden");
    }

    setText("player-striker", sb.striker ? sb.striker.name : "—");
    setText("player-non-striker", sb.non_striker ? sb.non_striker.name : "—");
    setText("player-bowler", sb.bowler ? sb.bowler.name : "—");

    const resultBanner = document.getElementById("match-result-banner");
    if (match.result_text && resultBanner) {
      resultBanner.textContent = match.result_text;
      resultBanner.classList.remove("hidden");
    } else if (resultBanner) {
      resultBanner.classList.add("hidden");
    }

    const strip = document.getElementById("recent-balls-strip");
    if (strip && Array.isArray(sb.recent_balls)) {
      strip.innerHTML = sb.recent_balls.length
        ? sb.recent_balls
            .slice(-12)
            .map((b) => {
              const info = ballBadgeInfo(b);
              return `<span class="ball-pill ${info.cls}" title="Over ${b.over}.${b.ball}">${esc(info.label)}</span>`;
            })
            .join("")
        : `<span class="text-xs text-slate-400">Waiting for first delivery...</span>`;
    }
  }

  function applyBallEvent(ball) {
    setText("score-main", `${ball.totalScore}/${ball.wickets}`);
    setText("score-overs", `${ball.overs} ov`);
    setText("score-innings", `Innings ${ball.innings}`);
    setText("player-striker", ball.striker || "—");
    setText("player-bowler", ball.bowler || "—");
    setText("last-seq-badge", `SEQ #${ball.seq}`);

    // Recompute exact RR from overs ("M.B" -> legal balls)
    const parts = String(ball.overs || "0.0").split(".");
    const legalBalls = (parseInt(parts[0] || "0", 10) * 6) + parseInt(parts[1] || "0", 10);
    if (legalBalls > 0) {
      setText("stat-rr", ((ball.totalScore * 6) / legalBalls).toFixed(2));
    }

    const strip = document.getElementById("recent-balls-strip");
    if (strip) {
      if (strip.textContent.includes("Waiting for first")) strip.innerHTML = "";
      const info = ballBadgeInfo(ball);
      const pill = document.createElement("span");
      pill.className = `ball-pill ${info.cls} kb-animate-in`;
      pill.title = `Over ${ball.over}.${ball.ball}`;
      pill.textContent = info.label;
      strip.appendChild(pill);
      while (strip.children.length > 12) strip.removeChild(strip.firstChild);
    }
  }

  function setText(id, val) {
    const el = document.getElementById(id);
    if (el) el.textContent = val;
  }

  return { renderFromMatch, applyBallEvent, ballBadgeInfo };
})();
