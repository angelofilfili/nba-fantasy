const players = [
    {
        name: "Jalen Brunson",
        pts: 28,
        reb: 4,
        ast: 8,
        stl: 2,
        blk: 0,
        threePM: 4,
        to: 3,
        fgm: 13,
        fga: 27,
        ftm: 7,
        fta: 8
    },

    {
        name: "Shai Gilgeous Alexander",
        pts: 30,
        reb: 6,
        ast: 5,
        stl: 2,
        blk: 1,
        threePM: 2,
        to: 2,
        fgm: 12,
        fga: 22,
        ftm: 12,
        fta: 12
    },

    {
        name: "Kevin Durant",
        pts: 30,
        reb: 6,
        ast: 3,
        stl: .5,
        blk: 1,
        threePM: 5,
        to: 2,
        fgm: 9,
        fga: 17,
        ftm: 8,
        fta: 9
    },
];

function calculateFantasyPoints(player)
// Calculates the fantasy points for the player
{
    return player.pts + player.reb + player.ast * 2 + player.stl * 4 + player.blk * 4
    + player.threePM - (player.to * 2) + player.fgm * 2 - player.fga + player.ftm - player.fta;
}

const tableBody = document.getElementById("player-rows");

const noPlayers = document.getElementById("search-status");

function renderPlayers(playerList)
{
    tableBody.textContent = "";

    if (playerList.length === 0)
    {
        noPlayers.textContent = "No players found.";
    }

    else
    {
        noPlayers.textContent = "";
    }

    for (const player of playerList)
    {
        const row = document.createElement("tr"); // creates a new row for each player

        const nameCell = document.createElement("td"); // Creates table data for player name and then after the same for stats
        const ptsCell = document.createElement("td");
        const rebCell = document.createElement("td");
        const astCell = document.createElement("td");
        const stlCell = document.createElement("td");
        const blkCell = document.createElement("td");
        const threeCell = document.createElement("td");
        const toCell = document.createElement("td");
        const fgmCell = document.createElement("td");
        const fgaCell = document.createElement("td");
        const ftmCell = document.createElement("td");
        const ftaCell = document.createElement("td");
        const fptsCell = document.createElement("td");



        // changes text content for each new table data
        nameCell.textContent = player.name;
        ptsCell.textContent = player.pts;
        rebCell.textContent = player.reb;
        astCell.textContent = player.ast;
        stlCell.textContent = player.stl;
        blkCell.textContent = player.blk;
        threeCell.textContent = player.threePM;
        toCell.textContent = player.to;
        fgmCell.textContent = player.fgm;
        fgaCell.textContent = player.fga;
        ftmCell.textContent = player.ftm;
        ftaCell.textContent = player.fta;
        fptsCell.textContent = calculateFantasyPoints(player);

        // Puts the data inside the row.
        row.appendChild(nameCell);
        row.appendChild(ptsCell);
        row.appendChild(rebCell);
        row.appendChild(astCell);
        row.appendChild(stlCell);
        row.appendChild(blkCell);
        row.appendChild(threeCell);
        row.appendChild(toCell);
        row.appendChild(fgmCell);
        row.appendChild(fgaCell);
        row.appendChild(ftmCell);
        row.appendChild(ftaCell);
        row.appendChild(fptsCell);

        tableBody.appendChild(row); // put the whole row inside the table body
    }
}

let sortByFpts = false;

const searchInput = document.getElementById("player-search");

function getMatchingPlayers()
{
    const query = searchInput.value.trim().toLowerCase(); // grabs current input value and trims and lowercases it
    const matchingPlayers = players.filter((player) =>  // checks for the current input to see if it matches a player's name
    {   
        const name = player.name.toLowerCase();
        return name.includes(query);
    });

    return matchingPlayers;
}

function updatePlayerTable()
{
    const matchingPlayers = getMatchingPlayers();

    if (sortByFpts === true)
    {
        matchingPlayers.sort((a, b) => calculateFantasyPoints(b) - calculateFantasyPoints(a));
    }

    renderPlayers(matchingPlayers);
};

searchInput.addEventListener("input", () => 
    {
        updatePlayerTable();
    }
);

renderPlayers(players);

const sortFPTS = document.getElementById("sort-fpts");

sortFPTS.addEventListener("click", () =>
    {
        sortByFpts = !sortByFpts;
        if (sortByFpts === true)
        {
            sortFPTS.textContent = "Restore Original Order";
        }
        else
        {
            sortFPTS.textContent = "Sort by Fantasy Points";
        }
        updatePlayerTable();
    }    
);


