FROM node:20-alpine

WORKDIR /app

# Ensure we use legacy peer deps if needed, but standard npm install is usually fine
COPY package*.json ./
RUN npm install --legacy-peer-deps

COPY . .

EXPOSE 3000

CMD ["npm", "start"]
