<?php
session_start();
$db = new mysqli('localhost', 'shop', getenv('DB_PASSWORD'), 'shop');
$id = $_GET['product'];
$res = $db->query("SELECT name, price FROM products WHERE id = $id");
$row = $res->fetch_assoc();
if (isset($_POST['qty'])) {
    $_SESSION['cart'][$id] = $_POST['qty'];
    $_SESSION['price'][$id] = $_POST['price'];
}
echo "<h2>" . $row['name'] . "</h2><p>" . $_GET['msg'] . "</p>";
include 'themes/' . ($_GET['theme'] ?? 'default') . '.php';
