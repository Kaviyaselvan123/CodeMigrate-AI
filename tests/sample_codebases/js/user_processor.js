// Sample JavaScript legacy file
const fs = require('fs');

function processUserData(user, scoreMultiplier) {
    var totalScore = user.score * scoreMultiplier;
    var status = totalScore > 100 ? "Qualified" : "Pending";
    return {
        id: user.id,
        name: user.name,
        totalScore: totalScore,
        status: status
    };
}

module.exports = processUserData;
