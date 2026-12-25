const express = require('express');
const app = express();
app.use(express.json());
app.use(require('./src/share/links'));
app.listen(3000);
