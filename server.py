from flask import Flask, session, request, jsonify
from datetime import timedelta, datetime
import sqlite3

app = Flask(__name__)
app.secret_key = 'la mia chiave di cifratura'

app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(minutes=25)

def get_db_connection():
    conn = sqlite3.connect('app_ecommerce.db')
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.row_factory = sqlite3.Row
    return conn

def valida_body_richiesta(data, lista_chiavi):
    if not data:
        return False, 'Formato non valido: manca body richiesta'

    if not isinstance(data, dict):
        return False, 'Formato non valido: il tipo dato deve essere un dizionario'

    for chiave in lista_chiavi:
        if data.get(chiave) == None:
            return False, f'Formato non valido: manca il campo obbligatorio {chiave}'

    return True, ''

@app.route('/api/inserisci_amministratore', methods=['POST'])
def inserisci_amministratore():
    if 'user' not in session:
        return jsonify({'esito': 'errore', 'messaggio': 'Utente non autenticato'}), 401

    if session['Ruolo'] != 'Amministratore':
        return jsonify({'esito': 'errore', 'messaggio': "Non hai i permessi per eseguire l'azione"}), 403

    data = request.get_json(silent=True)
    esito, messaggio = valida_body_richiesta(data, ['username', 'password'])

    if not esito:
        return jsonify({'esito': 'errore', 'messaggio': messaggio}), 400

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT Id FROM Utenti WHERE Username = ?', (data['username'],))

    if cursor.fetchone():
        cursor.close()
        conn.close()
        return jsonify({'esito': 'errore', 'messaggio': "Username già in uso"}), 400

    cursor.execute('''
        INSERT INTO Utenti (Username, Password, Ruolo)
        VALUES (?, ?, ?)
    ''', (data['username'], data['password'], 'Amministratore'))

    conn.commit()
    cursor.close()
    conn.close()

    return jsonify({'esito': 'successo', 'messaggio': "Admin creato"}), 200

@app.route('/api/login', methods=['POST'])
def login():
    data = request.get_json(silent=True)
    esito, messaggio = valida_body_richiesta(data, ['username', 'password'])

    if not esito:
        return jsonify({'esito': 'errore', 'messaggio': messaggio}), 400

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT Id, Ruolo FROM Utenti WHERE Username=? AND Password=?',
                   (data['username'], data['password']))

    res = cursor.fetchone()

    if not res:
        return jsonify({'esito': 'errore', 'messaggio': 'Credenziali non valide'}), 400

    session.permanent = True
    session['user'] = data['username']
    session['id'] = res['Id']
    session['Ruolo'] = res['Ruolo']

    return jsonify({'esito': 'successo', 'messaggio': 'Login OK'}), 200

@app.route('/api/logout', methods=['POST'])
def logout():
    if 'user' not in session:
        return jsonify({'esito': 'errore', 'messaggio': 'Non loggato'}), 401

    session.clear()
    return jsonify({'esito': 'successo', 'messaggio': 'Logout OK'}), 200

@app.route('/api/registrazione', methods=['POST'])
def registrazione():
    data = request.get_json(silent=True)
    esito, messaggio = valida_body_richiesta(data, ['username', 'password'])

    if not esito:
        return jsonify({'esito': 'errore', 'messaggio': messaggio}), 400

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT Id FROM Utenti WHERE Username=?', (data['username'],))

    if cursor.fetchone():
        return jsonify({'esito': 'errore', 'messaggio': 'Username già esistente'}), 400

    cursor.execute('''
        INSERT INTO Utenti (Username, Password, Ruolo)
        VALUES (?, ?, ?)
    ''', (data['username'], data['password'], 'Cliente'))

    conn.commit()
    return jsonify({'esito': 'successo', 'messaggio': 'Registrazione OK'}), 201

@app.route('/api/visualizza_prodotti', methods=['GET'])
def visualizza_prodotti():
    categoria = request.args.get('categoria')

    conn = get_db_connection()
    cursor = conn.cursor()

    if not categoria:
        cursor.execute('''
            SELECT P.Nome, C.Nome AS Categoria, P.Disponibilità, P.Prezzo
            FROM Prodotti P JOIN Categorie C ON P.Categoria=C.Id
            WHERE P.Disponibilità > 0
        ''')
        prodotti = [dict(r) for r in cursor.fetchall()]
    else:
        cursor.execute('SELECT Id FROM Categorie WHERE Nome=?', (categoria,))
        res = cursor.fetchone()

        if not res:
            return jsonify({'esito': 'errore', 'messaggio': 'Categoria non esistente'}), 404

        cursor.execute('''
            SELECT P.Nome, C.Nome AS Categoria, P.Disponibilità, P.Prezzo
            FROM Prodotti P JOIN Categorie C ON P.Categoria=C.Id
            WHERE P.Categoria=? AND P.Disponibilità>0
        ''', (res['Id'],))

        prodotti = [dict(r) for r in cursor.fetchall()]

    return jsonify({'esito': 'successo', 'prodotti': prodotti}), 200

@app.route('/api/nuovo_prodotto', methods=['POST'])
def nuovo_prodotto():
    if 'user' not in session:
        return jsonify({'esito': 'errore', 'messaggio': 'Non autenticato'}), 401

    if session['Ruolo'] != 'Amministratore':
        return jsonify({'esito': 'errore', 'messaggio': 'Non autorizzato'}), 403

    data = request.get_json(silent=True)
    esito, messaggio = valida_body_richiesta(data, ['Nome', 'Prezzo', 'Disponibilità', 'Categoria'])

    if not esito:
        return jsonify({'esito': 'errore', 'messaggio': messaggio}), 400

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT Id FROM Categorie WHERE Nome=?', (data['Categoria'],))
    res = cursor.fetchone()

    if not res:
        return jsonify({'esito': 'errore', 'messaggio': 'Categoria non esistente'}), 400

    cursor.execute('''
        INSERT INTO Prodotti (Nome, Categoria, Prezzo, Disponibilità)
        VALUES (?, ?, ?, ?)
    ''', (data['Nome'], res['Id'], data['Prezzo'], data['Disponibilità']))

    conn.commit()
    return jsonify({'esito': 'successo', 'messaggio': 'Prodotto inserito'}), 201

@app.route('/api/ordina', methods=['POST'])
def ordina():
    if 'user' not in session:
        return jsonify({'esito': 'errore', 'messaggio': 'Non autenticato'}), 401

    if session['Ruolo'] != 'Cliente':
        return jsonify({'esito': 'errore', 'messaggio': 'Solo clienti'}), 403

    data = request.get_json(silent=True)
    esito, messaggio = valida_body_richiesta(data, ['IdProdotto', 'Quantità'])

    if not esito:
        return jsonify({'esito': 'errore', 'messaggio': messaggio}), 400

    conn = get_db_connection()
    cursor = conn.cursor()

    cursor.execute('SELECT Disponibilità, Prezzo FROM Prodotti WHERE Id=?', (data['IdProdotto'],))
    res = cursor.fetchone()

    if not res:
        return jsonify({'esito': 'errore', 'messaggio': 'Prodotto non valido'}), 404

    if res['Disponibilità'] < data['Quantità']:
        return jsonify({'esito': 'errore', 'messaggio': 'Non disponibile'}), 400

    cursor.execute('UPDATE Prodotti SET Disponibilità=? WHERE Id=?',
                   (res['Disponibilità'] - data['Quantità'], data['IdProdotto']))

    cursor.execute('''
        INSERT INTO Ordini (IdUtente, IdProdotto, Quantità, Importo, Data)
        VALUES (?, ?, ?, ?, ?)
    ''', (session['id'], data['IdProdotto'], data['Quantità'],
         data['Quantità'] * res['Prezzo'], datetime.now().strftime('%Y-%m-%d')))

    conn.commit()
    return jsonify({'esito': 'successo', 'messaggio': 'Ordine fatto'}), 200

@app.route('/api/visualizza_ordini', methods=['GET'])
def visualizza_ordini():
    if 'user' not in session:
        return jsonify({'esito': 'errore', 'messaggio': 'Non autenticato'}), 401

    if session['Ruolo'] != 'Cliente':
        return jsonify({'esito': 'errore', 'messaggio': 'Non autorizzato'}), 403

    start_date = request.args.get('start_date')

    conn = get_db_connection()
    cursor = conn.cursor()

    if not start_date:
        cursor.execute('''
            SELECT P.Nome, O.Quantità, O.Importo, O.Data
            FROM Ordini O JOIN Prodotti P ON O.IdProdotto=P.Id
            WHERE O.IdUtente=?
        ''', (session['id'],))
    else:
        data_param = datetime.strptime(start_date, "%Y-%m-%d")
        if data_param > datetime.now():
            return jsonify({'esito': 'errore', 'messaggio': 'Data futura'}), 400

        cursor.execute('''
            SELECT P.Nome, O.Quantità, O.Importo, O.Data
            FROM Ordini O JOIN Prodotti P ON O.IdProdotto=P.Id
            WHERE O.IdUtente=? AND O.Data>=?
        ''', (session['id'], start_date))

    ordini = [dict(r) for r in cursor.fetchall()]

    return jsonify({'esito': 'successo', 'ordini': ordini}), 200

if __name__ == '__main__':
    app.run(debug=True)
